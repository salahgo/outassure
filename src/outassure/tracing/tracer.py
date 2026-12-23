"""Dynamic dependency capture for one task execution.

Captured footprint (the set phi(t) of the formal model):

* code units executed from project roots   (``sys.monitoring`` PY_START, Py>=3.12)
* data files read / directories listed      (``sys.addaudithook``: open, os.listdir, os.scandir, glob.glob)
* configuration keys read                   (``TrackedConfig``)
* installed distributions imported          (``sys.modules`` -> ``importlib.metadata``)
* platform / interpreter / accelerator      (fingerprint)
* opacity signals                           (subprocess / os.system / ctypes.dlopen / compiled
                                              extensions inside the project) -> conservative fallback

Not captured (explicitly unsupported, D124): metadata probes that open no file, such as ``os.path.exists``,
``os.stat`` or ``os.access``; Python raises no audit event for them. A task whose behaviour depends on the
existence or metadata of a file it never opens or lists violates trace completeness (A2) and is outside the
guarantee.

PY_START callbacks return ``DISABLE`` after the first event for a code object,
so steady-state overhead is close to zero (each code location reports once).
"""
from __future__ import annotations

import os
import platform
import sys
from collections.abc import Mapping, MutableMapping
from pathlib import Path

_IGNORED_PREFIXES = ("/proc", "/sys", "/dev", "/etc", "/usr/share/zoneinfo")


class TrackedConfig(Mapping):
    """Read-only mapping that records which (nested) keys were read.

    Iterating over a mapping records ``path.*`` (the whole sub-tree is a
    dependency), which keeps the analysis conservative for code that loops
    over configuration sections.
    """

    def __init__(self, data: Mapping, log: set[str] | None = None, prefix: str = ""):
        self._d = data
        self._log = log if log is not None else set()
        self._p = prefix

    def _wrap(self, k, v):
        path = f"{self._p}{k}"
        if isinstance(v, Mapping):
            return TrackedConfig(v, self._log, path + ".")
        self._log.add(path)
        return v

    def __getitem__(self, k):
        v = self._d[k]
        if not isinstance(v, Mapping):
            self._log.add(f"{self._p}{k}")
        return self._wrap(k, v)

    def get(self, k, default=None):
        if k in self._d:
            return self[k]
        self._log.add(f"{self._p}{k}")  # absence is also information
        return default

    def __iter__(self):
        self._log.add(f"{self._p}*")
        return iter(self._d)

    def __len__(self):
        self._log.add(f"{self._p}*")
        return len(self._d)

    def __contains__(self, k):
        self._log.add(f"{self._p}{k}")
        return k in self._d

    def to_dict(self):
        self._log.add(f"{self._p}*")
        return _plain(self._d)

    @property
    def accessed(self) -> set[str]:
        return self._log


def _plain(d):
    if isinstance(d, Mapping):
        return {k: _plain(v) for k, v in d.items()}
    return d


def flatten_config(d: Mapping, prefix: str = "") -> dict[str, object]:
    out = {}
    for k, v in d.items():
        p = f"{prefix}{k}"
        if isinstance(v, Mapping):
            out.update(flatten_config(v, p + "."))
        else:
            out[p] = v
    return out


_RUNPY = os.sep + "runpy.py"

# System-introspection tools that read only /proc, /sys or the driver (D42). A subprocess running one of them, with no
# argument that is a path, cannot read project or data files, so it does not make a task opaque. Libraries call them
# routinely (joblib/loky counts physical cores with `lscpu`); any other command keeps the conservative rule.
PROBE_COMMANDS = {"lscpu", "nproc", "uname", "nvidia-smi", "getconf", "hostname"}


def is_probe_event(event: str) -> bool:
    """True for a recorded opaque event 'subprocess.Popen:(exe, [args], ...)' that runs a probe command."""
    import ast as _ast
    if not event.startswith("subprocess.Popen:"):
        return False
    try:
        exe, args = _ast.literal_eval(event.split(":", 1)[1])[:2]
    except Exception:
        return False  # truncated or unparsable record: stay conservative
    if isinstance(args, (str, bytes)):
        args = [args]
    name = os.path.basename(os.fsdecode(exe if exe else args[0]))
    return name in PROBE_COMMANDS and not any(os.sep in os.fsdecode(a) for a in list(args)[1:])


def _from_importer(depth: int = 12) -> bool:
    """True if the read is the import system (or runpy executing a script) loading source to execute it; the
    executed code is tracked at unit level, so such reads are not data dependencies (D31)."""
    f = sys._getframe(2)
    for _ in range(depth):
        if f is None:
            return False
        fn = f.f_code.co_filename
        if fn.startswith("<frozen importlib") or fn.endswith(_RUNPY):
            return True
        f = f.f_back
    return False


class Tracer:
    TOOL = None

    def __init__(self, project_roots: list[str], data_roots: list[str] | None = None):
        self.project_roots = [str(Path(r).resolve()) + os.sep for r in project_roots]
        self.data_roots = [str(Path(r).resolve()) + os.sep for r in (data_roots or [])]
        self.code: set[tuple[str, str]] = set()  # (abs filename, co_qualname)
        self.module_lines: set[tuple[str, int]] = set()  # lines executed in module-level code objects
        self.reads: set[str] = set()
        self.writes: set[str] = set()
        self.listings: set[str] = set()
        self.imported_sources: set[str] = set()  # project .py files read by the import system
        self.real: dict[str, str] = {}  # read/listed path -> resolved real path when different (symlinks; D31)
        self.opaque_events: list[str] = []
        self._active = False

    # -- code ---------------------------------------------------------------
    def _on_start(self, code, offset):
        fn = code.co_filename
        for r in self.project_roots:
            if fn.startswith(r):
                self.code.add((fn, code.co_qualname))
                if code.co_qualname == "<module>":
                    # line events for module bodies only: tells whether a __main__ block ran
                    sys.monitoring.set_local_events(Tracer.TOOL, code, sys.monitoring.events.LINE)
                break
        return sys.monitoring.DISABLE

    def _on_line(self, code, line):
        self.module_lines.add((code.co_filename, line))
        return sys.monitoring.DISABLE

    # -- I/O ----------------------------------------------------------------
    def _audit(self, event, args):
        if not self._active:
            return
        try:
            if event == "open":
                path, mode, flags = args
                if not isinstance(path, (str, bytes, os.PathLike)):
                    return
                p = os.path.abspath(os.fsdecode(path))
                if p.startswith(_IGNORED_PREFIXES) or p.endswith((".pyc", ".pyi")):
                    return
                rp = os.path.realpath(p)
                if rp != p:
                    self.real[p] = rp
                if p.endswith(".py"):
                    if not any(p.startswith(r) for r in self.project_roots):
                        return
                    # import-system reads are covered by executed code units (or by the file-level
                    # fallback for imports that executed nothing); any other read is a data dependency
                    if _from_importer():
                        self.imported_sources.add(p)
                        return
                # an open can both read and write (D124): "r+" and "a+" read the existing contents, "w"/"w+"/"x"
                # truncate or create and do not. A read counts as a dependency unless this task wrote the file first.
                writing = reading = False
                if isinstance(mode, str):
                    writing = any(c in mode for c in "wax+")
                    reading = "r" in mode or ("a" in mode and "+" in mode)
                elif isinstance(flags, int):
                    acc = flags & (os.O_RDONLY | os.O_WRONLY | os.O_RDWR)
                    writing = bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT))
                    reading = acc in (os.O_RDONLY, os.O_RDWR) and not flags & os.O_TRUNC
                if reading and p not in self.writes:
                    self.reads.add(p)
                if writing:
                    self.writes.add(p)
            elif event in ("os.listdir", "os.scandir", "glob.glob"):
                if _from_importer():
                    return  # import-system scans of sys.path entries are not data dependencies (A4)
                path = args[0] if args else "."
                if isinstance(path, (str, bytes, os.PathLike)):
                    lp = os.path.abspath(os.fsdecode(path))
                    self.listings.add(lp)
                    rlp = os.path.realpath(lp)
                    if rlp != lp:
                        self.real[lp] = rlp
            elif event in ("subprocess.Popen", "os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork",
                           "os.forkpty"):
                # reads in child processes are not observed (multiprocessing workers, forked children): R3, D41
                self.opaque_events.append(f"{event}:{str(args)[:120]}")
            elif event in ("ctypes.dlopen", "ctypes.call_function"):
                # a project library, or any foreign call made *from project code* (e.g. libc fopen), can read
                # files the audit hook does not see: the task becomes opaque (workplan R4, decision log D26)
                name = str(args[0]) if args else ""
                if any(name.startswith(r) for r in self.project_roots) or self._called_from_project():
                    self.opaque_events.append(f"{event}:{name[:80]}")
        except Exception:  # never let tracing break the task
            pass

    def _called_from_project(self) -> bool:
        """True if the code that *directly* invokes ctypes (first frame outside the ctypes package and this
        module) belongs to the project.  Libraries that use ctypes internally (uuid, platform probes, ...) while
        being imported from project code do not make a task opaque."""
        f = sys._getframe(2)
        while f is not None:
            fn = f.f_code.co_filename
            if (os.sep + "ctypes" + os.sep) in fn or fn == __file__:
                f = f.f_back
                continue
            return any(fn.startswith(r) for r in self.project_roots)
        return False

    def start(self):
        mon = sys.monitoring
        tool = mon.COVERAGE_ID
        if mon.get_tool(tool) is None:
            mon.use_tool_id(tool, "outassure")
        Tracer.TOOL = tool
        mon.register_callback(tool, mon.events.PY_START, self._on_start)
        mon.register_callback(tool, mon.events.LINE, self._on_line)
        mon.set_events(tool, mon.events.PY_START)
        mon.restart_events()
        sys.addaudithook(self._audit)  # audit hooks cannot be removed; guarded by _active
        self._watch_spawn()
        self._active = True

    def _watch_spawn(self):
        """multiprocessing's spawn/forkserver start methods create interpreters through _posixsubprocess without an
        audit event: wrap the helper so that such a task is marked opaque (D41)."""
        try:
            import multiprocessing.util as mpu
        except Exception:
            return
        orig = mpu.spawnv_passfds
        if getattr(orig, "_outassure", False):
            return
        tracer = self

        def spawnv_passfds(path, args, passfds):
            if tracer._active:
                tracer.opaque_events.append(f"multiprocessing.spawn:{str(args)[:80]}")
            return orig(path, args, passfds)

        spawnv_passfds._outassure = True
        mpu.spawnv_passfds = spawnv_passfds

    def stop(self):
        self._active = False
        mon = sys.monitoring
        mon.set_events(Tracer.TOOL, 0)
        mon.register_callback(Tracer.TOOL, mon.events.PY_START, None)
        mon.register_callback(Tracer.TOOL, mon.events.LINE, None)

    # -- environment ----------------------------------------------------------
    def compiled_project_modules(self) -> list[str]:
        out = []
        for m in list(sys.modules.values()):
            f = getattr(m, "__file__", None) or ""
            if f.endswith((".so", ".pyd")) and any(f.startswith(r) for r in self.project_roots):
                out.append(f)
        return out


def environment_footprint() -> dict[str, str]:
    """Installed distributions actually imported by the task, plus platform facts."""
    import importlib.metadata as md

    try:
        pkg2dist = md.packages_distributions()
    except Exception:
        pkg2dist = {}
    stdlib = set(getattr(sys, "stdlib_module_names", ()))
    env: dict[str, str] = {}
    for name in list(sys.modules):
        top = name.split(".")[0]
        if top in stdlib or top.startswith("_") or top in env or top == "outassure":
            continue  # the measuring instrument itself is not a dependency of the research task
        for dist in pkg2dist.get(top, []):
            try:
                env[f"dist:{dist.lower()}"] = md.version(dist)
            except Exception:
                pass
    env["python"] = platform.python_version()
    env["platform"] = f"{platform.system()}-{platform.machine()}"
    if "torch" in sys.modules:
        try:
            import torch

            if torch.cuda.is_available() and torch.cuda.is_initialized():
                env["accelerator"] = torch.cuda.get_device_name(torch.cuda.current_device())
                env["cuda"] = str(torch.version.cuda)
                env["cudnn"] = str(torch.backends.cudnn.version())
        except Exception:
            pass
    return env
