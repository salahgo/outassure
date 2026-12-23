"""Research states and dependency atoms.

A *research state* R = (C, D, E, W, P, A, H) is materialised as a directory
containing the code roots (C), data roots (D), the specification ``spec.yaml``
(W: tasks, P: configuration, H: claims) and is executed with a given Python
interpreter (E).  Artifacts (A) live in the run store.

A *dependency atom* is a typed, content-addressed item a task execution read:

    code:<root>:<relpath>::<qualname>   AST digest of a code unit
    file:<root>:<relpath>               byte digest of a source file (file-level baselines)
    data:<label>:<relpath> | data:abs:<path>   byte digest of a data file
    list:<label>:<relpath>              digest of a directory listing
    param:<task|global>.<key.path>      digest of a configuration value
    env:<name>                          version string (distribution, python, platform, accelerator)
    art:<task>                          digest of an upstream task's outputs
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import sqlite3
import threading
from dataclasses import dataclass, field
from pathlib import Path

from .codeindex import CodeIndex, build_index, resolve_qualname, scan_reflective
from .spec import ProjectSpec, load_spec
from .tracer import flatten_config


def _h(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:20]


def content_outputs(outputs, store_root=None):
    """Outputs with artifact paths replaced by the digest of the artifact's bytes.

    Task outputs may contain the path of an artifact file; the path embeds the state name, so comparing raw outputs
    across states reports a spurious change.  Equality of results means equality of content.
    """
    def norm(v):
        if isinstance(v, dict):
            return {k: norm(x) for k, x in v.items()}
        if isinstance(v, list):
            return [norm(x) for x in v]
        if isinstance(v, str) and ("/artifacts_r" in v) and os.path.isfile(v):
            with open(v, "rb") as f:
                return "sha256:" + hashlib.sha256(f.read()).hexdigest()
        return v
    return norm(outputs)


def value_digest(v) -> str:
    return _h(json.dumps(v, sort_keys=True, default=str).encode())


MISSING = "missing"  # value bottom of an atom that does not exist in a state
# Hermetic worker environment (D39): tasks see only these variables of the invoking process, plus runner controls and
# the variables a state declares (env_vars). Everything else (shell and session variables) is not part of a research
# state and is unset for the task.
HERMETIC_BASE = ("PATH", "HOME", "LANG", "LANGUAGE", "LC_ALL", "LC_CTYPE", "TMPDIR", "TZ", "USER", "LOGNAME",
                 "LD_LIBRARY_PATH", "XDG_CACHE_HOME")
HERMETIC_PREFIXES = ("CUDA_", "NVIDIA_", "OUTASSURE_")


def in_hermetic_base(name: str) -> bool:
    return name in HERMETIC_BASE or name.startswith(HERMETIC_PREFIXES)


def hermetic_base_env() -> dict[str, str]:
    return {k: v for k, v in os.environ.items() if in_hermetic_base(k)}
_TMP = os.path.realpath(tempfile.gettempdir()) + os.sep


class DigestCache:
    """Content digests computed from current bytes; records are safe across threads.

    D76: size, mtime, ctime and inode can all collide after a replacement on tmpfs.
    Retain metadata and digest records for compatibility, but never infer byte
    equality from those metadata alone. Files must remain immutable during hashing.
    """

    def __init__(self, path: str | Path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(path), check_same_thread=False, timeout=60)
        self._db.execute("CREATE TABLE IF NOT EXISTS d2 (p TEXT PRIMARY KEY, sz INT, mt INT, ct INT, ino INT, h TEXT)")
        self._lock = threading.Lock()

    def file(self, p: str | Path) -> str | None:
        p = str(p)
        try:
            st = os.stat(p)
        except OSError:
            return None
        if not os.path.isfile(p):
            return None
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 22), b""):
                h.update(chunk)
        d = h.hexdigest()[:20]
        with self._lock:
            self._db.execute("REPLACE INTO d2 VALUES (?,?,?,?,?,?)",
                             (p, st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_ino, d))
            self._db.commit()
        return d

    @staticmethod
    def listing(p: str | Path) -> str | None:
        try:
            return _h("\n".join(sorted(os.listdir(p))).encode())
        except OSError:
            return None


@dataclass
class ResearchState:
    name: str
    base: Path
    python: str = ""  # interpreter defining environment E (empty = current)
    spec: ProjectSpec = field(init=False)
    _index: dict[str, CodeIndex] = field(default_factory=dict, init=False, repr=False)
    env_vars: dict[str, str] = field(default_factory=dict)  # environment variables the state executes with

    def __post_init__(self):
        self.base = Path(self.base).resolve()
        self.spec = load_spec(self.base / "spec.yaml")

    @property
    def roots(self) -> dict[str, Path]:
        r = {k: (self.base / v).resolve() for k, v in self.spec.roots.items()}
        r["harness"] = (self.base / self.spec.harness).resolve()
        return r

    @property
    def data_roots(self) -> dict[str, Path]:
        return {k: (self.base / v).resolve() for k, v in self.spec.data_roots.items()}

    def index(self, label: str, fresh_name_refinement: bool = True) -> CodeIndex:
        key = f"{label}:{fresh_name_refinement}"
        if key not in self._index:
            self._index[key] = build_index(self.roots[label], fresh_name_refinement, tiers=self.reflective_tiers())
        return self._index[key]

    def resolve_module(self, name: str) -> str:
        """Where a top-level import ``name`` resolves among the project roots (worker sys.path order: code roots
        last-inserted first, then the harness), or "<ext>" if no project root provides it (assumption A4 made
        checkable: a new project file shadowing a library module changes this value)."""
        order = list(self.roots.items())[::-1]
        for lab, root in [o for o in order if o[0] != "harness"] + [("harness", self.roots["harness"])]:
            for cand in (root / f"{name}.py", root / name / "__init__.py", root / name):
                if cand.exists():
                    return f"{lab}:{cand.relative_to(root)}"
        return "<ext>"

    def effective_env(self) -> dict[str, str]:
        """Environment a replicate of this state executes with (runner defaults + state overrides)."""
        env = hermetic_base_env()
        for v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
            env.setdefault(v, "1")
        env.update(self.env_vars)
        return env

    def reflective_tiers(self) -> set[str]:
        """Union of reflective tiers over all code roots of the state (workplan T2)."""
        if "_tiers" not in self._index:
            tiers: dict[str, dict] = {}
            for lab, root in self.roots.items():
                if root.exists():
                    for t, d in scan_reflective(root).items():
                        tiers.setdefault(t, {}).update({f"{lab}:{k}": v for k, v in d.items()})
            self._index["_tiers"] = tiers  # type: ignore[assignment]
        return set(self._index["_tiers"])  # type: ignore[arg-type]

    def task_config(self, task_id: str) -> dict:
        """Effective configuration of a task: global config overlaid by task config."""
        cfg = json.loads(json.dumps(self.spec.config))
        _deep_update(cfg, self.spec.task(task_id).config)
        return cfg

    # -- atom valuation (val_R) ------------------------------------------------
    def locate(self, abs_path: str) -> tuple[str, str] | None:
        """Map an absolute path to (label, relpath) for code or data roots."""
        best = None
        for lab, root in list(self.roots.items()) + list(self.data_roots.items()):
            r = str(root) + os.sep
            if abs_path.startswith(r) and (best is None or len(r) > len(best[2])):
                best = (lab, abs_path[len(r):], r)
        return (best[0], best[1]) if best else None

    def resolve_path(self, label: str, rel: str) -> Path:
        if label == "abs":
            return Path(rel)
        if label in self.roots:
            return self.roots[label] / rel
        return self.data_roots[label] / rel


def _deep_update(a: dict, b: dict):
    for k, v in b.items():
        if isinstance(v, dict) and isinstance(a.get(k), dict):
            _deep_update(a[k], v)
        else:
            a[k] = v


def _env_prefixes() -> tuple[str, ...]:
    import site
    import sys

    pre = {sys.prefix, sys.base_prefix, sys.exec_prefix}
    try:
        pre.update(site.getsitepackages())
    except Exception:
        pass
    return tuple(str(Path(p).resolve()) + os.sep for p in pre if p)


_ENV_PREFIXES = _env_prefixes()


def normalise_footprint(state: ResearchState, task_id: str, fp: dict, digests: DigestCache,
                        input_digests: dict[str, str]) -> dict[str, str]:
    """Turn a raw worker footprint into a map atom -> digest under ``state``.

    Atoms that cannot be attributed precisely fall back to coarser, sound atoms:
    code objects that do not resolve to a unit -> file atom; compiled project
    modules or subprocess/dlopen events -> ``opaque`` marker (handled by impact analysis).
    """
    atoms: dict[str, str] = {}
    roots = state.roots
    for fn, qual in fp["code_objects"]:
        loc = None
        for lab, root in roots.items():
            r = str(root) + os.sep
            if fn.startswith(r):
                loc = (lab, fn[len(r):])
                break
        if loc is None:
            continue
        lab, rel = loc
        idx = state.index(lab)
        uid = resolve_qualname(idx, rel, qual)
        if uid is None:
            atoms[f"file:{lab}:{rel}"] = idx.file_digests.get(rel, MISSING)
        else:
            atoms[f"code:{lab}:{uid}"] = idx.units[uid].digest
            # module skeleton of every module whose code ran is an implicit dependency
            mod = f"{rel}::<module>"
            if mod in idx.units:
                atoms[f"code:{lab}:{mod}"] = idx.units[mod].digest
    code_dirs = tuple(str(r) + os.sep for r in roots.values())
    env_prefixes = _ENV_PREFIXES
    if state.python:  # the state's own interpreter/venv (may differ from the analysing process)
        env_prefixes = env_prefixes + (str(Path(state.python).absolute().parents[1]) + os.sep,)
    data_dirs = tuple(str(r) + os.sep for r in state.data_roots.values())
    executed_files = {fn for fn, _ in fp["code_objects"]}
    for fn in fp.get("imported_sources", []):
        if fn in executed_files:
            continue
        loc = state.locate(fn)
        if loc and loc[0] in roots:
            # the importer read this module but none of its code ran (e.g. SyntaxError/ImportError):
            # its outcome still depends on the file, so depend on it at file level
            atoms[f"file:{loc[0]}:{loc[1]}"] = state.index(loc[0]).file_digests.get(loc[1], MISSING)
    for fn, line in fp.get("module_lines", []):
        for lab, root in roots.items():
            r = str(root) + os.sep
            if fn.startswith(r):
                rel = fn[len(r):]
                u = state.index(lab).units.get(f"{rel}::<main>")
                if u is not None and u.lineno <= line <= u.end_lineno:
                    atoms[f"code:{lab}:{rel}::<main>"] = u.digest
                break
    real = fp.get("real_paths") or {}
    for p in fp["reads"]:
        if p.startswith(env_prefixes):
            continue  # files shipped inside installed distributions are covered by env:dist atoms
        loc = state.locate(p)
        if loc is None and p in real and state.locate(real[p]) is not None:
            p = real[p]  # read through a symlink outside the roots (e.g. a temporary working directory; D31)
            loc = state.locate(p)
        key = f"data:{loc[0]}:{loc[1]}" if loc else f"data:abs:{p}"
        d = digests.file(p)
        if d is None and loc is None and p.startswith(_TMP):
            continue  # a temporary file or directory created and removed during the run is not an input
        # a read of a path that does not exist (failed open) is a dependency on its absence: value bottom (D32)
        atoms[key] = d or MISSING
    for p in fp["listings"]:
        if state.locate(p) is None and p in real and state.locate(real[p]) is not None:
            p = real[p]
        q = p.rstrip(os.sep) + os.sep
        if q.startswith(env_prefixes) or (q.startswith(code_dirs) and not q.startswith(data_dirs)) \
                or q in code_dirs:
            continue  # import-system scans; module resolution is covered by code/env atoms (assumption A4)
        loc = state.locate(p)
        key = f"list:{loc[0]}:{loc[1]}" if loc else f"list:abs:{p}"
        d = DigestCache.listing(p)
        if d is None and loc is None and p.startswith(_TMP):
            continue
        atoms[key] = d or MISSING  # listing of a missing directory: absence (D32)
    cfg = flatten_config(state.task_config(task_id))
    for k in fp["config_keys"]:
        if k.endswith("*"):
            pre = k[:-1]
            sub = {kk: vv for kk, vv in cfg.items() if kk.startswith(pre)}
            atoms[f"param:{k}"] = value_digest(sub)
        else:
            atoms[f"param:{k}"] = value_digest(cfg.get(k, "<absent>"))
    for k, v in fp["env"].items():
        atoms[f"env:{k}"] = str(v)
    for k, v in (fp.get("env_vars") or {}).items():
        atoms[f"envvar:{k}"] = "<unset>" if v is None else str(v)
    for m in fp.get("imports") or []:
        atoms[f"import:{m}"] = state.resolve_module(m)
    for t, d in input_digests.items():
        atoms[f"art:{t}"] = d
    from .tracer import is_probe_event
    if [e for e in fp.get("opaque") or [] if not is_probe_event(e)] or fp.get("compiled_project_modules"):
        atoms["opaque:"] = "1"  # (system-introspection probes such as lscpu do not count; D42)
    for so in fp.get("compiled_project_modules", []):
        loc = state.locate(so)
        if loc:
            # the compiled module's sources are tracked at file level (file atoms of every
            # non-.py source in that root; see impact.opaque handling)
            atoms[f"compiled:{loc[0]}:{loc[1]}"] = digests.file(so) or MISSING
    return atoms
