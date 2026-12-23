"""Shared machinery of the takeover experiments (decision log D140)."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "experiments")]
from casekit import UPSTREAM, case_meta  # noqa: E402
from outassure.tracing.state import ResearchState, content_outputs  # noqa: F401  # noqa: E402
from outassure import package, sandbox, workdir  # noqa: E402
from outassure.record import Trace  # noqa: E402

DEV = ["louvain", "vader", "qian"]
CASES = DEV + ["airbench", "bardi", "camara", "casco", "causality", "evalsub", "lima", "omeragic", "petcu", "peters",
               "verma", "wagner"]
# inputs that the isolated run revealed and no specification declared (D140 A1): absolute paths outside the state
HIDDEN = {"wagner": [str(ROOT / "data/raw/torchvision/data")]}
HDD = workdir("takeover")
FAST = ROOT / "work" / "takeover_env"  # hard-link trees of interpreters; must be on the file system of work/envs
RES = ROOT / "results"
_locks: dict[str, threading.Lock] = {}
_ll = threading.Lock()


def lock(k: str) -> threading.Lock:
    with _ll:
        return _locks.setdefault(k, threading.Lock())


def versions(case: str) -> list[dict]:
    """Historical versions of a case, oldest first, with the tasks that succeeded in the archived full runs."""
    seen, rows = set(), []
    f = ROOT / "results/raw/changes" / f"{case}.jsonl"
    recs = [json.loads(l) for l in open(f)]
    store = ROOT / "results/store"
    for r in recs:
        if r["kind"] != "historical" or r["id"] in seen or r.get("status") == "materialize_failed":
            continue
        seen.add(r["id"])
        ok = []
        d = store / f"{case}@{r['id']}"
        for t in sorted(p.name for p in d.iterdir() if p.is_dir()) if d.exists() else []:
            q = d / t / "r0.json"
            if q.exists() and json.loads(q.read_text())["status"] == "ok":
                ok.append(t)
        rows.append({"id": r["id"], "commit": r["commit"], "date": r["date"], "ok": ok})
    repo = UPSTREAM / case_meta(case)["upstream_dir"]
    order = subprocess.run(["git", "-C", str(repo), "log", "--topo-order", "--reverse", "--all", "--format=%h"],
                           capture_output=True, text=True, check=True).stdout.split()
    pos = {h: i for i, h in enumerate(order)}
    rows.sort(key=lambda r: next((pos[h] for h in pos if h.startswith(r["commit"]) or r["commit"].startswith(h)),
                                 1 << 30))
    return rows


def python_of(case: str) -> str:
    for l in open(ROOT / "results/raw/changes" / f"{case}.jsonl"):
        p = json.loads(l).get("python")
        if p and "sci-alt" not in p:
            return p
    return str(ROOT / ".venv/bin/python")


class Case:
    """One case: its interpreter environment, states and data, with cached partial trees."""

    def __init__(self, name: str):
        self.name = name
        self.python = python_of(name)
        self.env_root = str(Path(self.python).parents[1])
        self.env_entries = package.scan(self.env_root)
        self.work = HDD / name
        self.work.mkdir(parents=True, exist_ok=True)
        self.fast = FAST / Path(self.env_root).name
        self.fast.mkdir(parents=True, exist_ok=True)
        self._dig: dict[tuple, str] = {}

    # -- trees -----------------------------------------------------------------
    def state(self, sid: str) -> ResearchState:
        return ResearchState(f"{self.name}@{sid}", ROOT / "work/states" / self.name / f"{self.name}@{sid}")

    def data_mounts(self, sid: str) -> dict[str, str]:
        """Data directories reached through symbolic links of the state (absolute target -> same path)."""
        base = ROOT / "work/states" / self.name / f"{self.name}@{sid}"
        out = {}
        for p in base.iterdir():
            if p.is_symlink() and p.is_dir():
                out[os.readlink(p)] = str(p.resolve())
        for p in HIDDEN.get(self.name, ()):
            out[p] = str(Path(p).resolve())
        return out

    def entries(self, sid: str) -> dict:
        base = (ROOT / "work/states" / self.name / f"{self.name}@{sid}").resolve()
        return {k: v for k, v in package.scan(base, skip_cache=True).items() if k != ".state.json"}

    def file_digest(self, sid: str, rel: str, e) -> str:
        base = (ROOT / "work/states" / self.name / f"{self.name}@{sid}").resolve()
        k = (sid, rel)
        if k not in self._dig:
            self._dig[k] = package.digest(base / rel) if e[0] == "f" else repr(e)
        return self._dig[k]

    def env_tree(self, keep: set[str] | None, mode: str, dirs: set[str] | None = None) -> tuple[str, dict]:
        if keep is None:
            return self.env_root, {"kept": sum(e[0] == "f" for e in self.env_entries.values()), "dropped": 0,
                                   "kept_bytes": sum(e[1] for e in self.env_entries.values() if e[0] == "f"),
                                   "dropped_bytes": 0}
        with lock("env" + self.name):
            sh = self.fast / "shadow"
            if mode == "shadow" and not sh.exists():
                package.build(self.env_root, sh, set(), "shadow", self.env_entries)
            h = hashlib.sha256(json.dumps([mode, sorted(keep), sorted(dirs or ()) if mode == "bare" else []])
                               .encode()).hexdigest()[:16]
            d, meta = self.fast / h, self.fast / f"{h}.json"
            if not meta.exists():
                shutil.rmtree(d, ignore_errors=True)
                s = package.build(self.env_root, d, keep, mode, self.env_entries, dirs_seen=dirs,
                                  shadow_root=str(sh) if mode == "shadow" else None)
                meta.write_text(json.dumps(s))
            return str(d), json.loads(meta.read_text())

    def state_tree(self, sid: str, dropped: set[str] | None, mode: str, dirs=()) -> str:
        """Tree of version ``sid`` in which ``dropped`` files are shadows or missing."""
        base = (ROOT / "work/states" / self.name / f"{self.name}@{sid}").resolve()
        ent = self.entries(sid)
        drop = sorted(dropped or ())
        h = hashlib.sha256(json.dumps([sid, mode if drop else "full", drop, sorted(dirs) if mode == "bare" and drop else []]).encode()).hexdigest()[:16]
        d = self.work / "trees" / h
        with lock("st" + str(d)):
            if not d.exists():
                d.parent.mkdir(parents=True, exist_ok=True)
                keep = {k for k, e in ent.items() if e[0] == "f"} - set(drop)
                package.build(base, d, keep if drop else None, mode, ent, dirs_seen=set(dirs))
        return str(d)

    def data_tree(self, target: str, keep: set[str] | None, mode: str, dirs: set[str] | None = None) -> str:
        """Partial copy of a data directory (on the same disk, so that kept files can be hard links)."""
        if keep is None:
            return str(Path(target).resolve())
        h = hashlib.sha256(json.dumps([target, mode, sorted(keep), sorted(dirs or ())]).encode()).hexdigest()[:16]
        d = self.work / "data" / h
        with lock("da" + str(d)):
            if not d.exists():
                d.parent.mkdir(parents=True, exist_ok=True)
                package.build(Path(target).resolve(), d, keep, mode, dirs_seen=dirs)
        return str(d)

    # -- execution ---------------------------------------------------------------
    def run_task(self, sid: str, task: str, seed: int, state_tree: str, env_tree: str, data: dict[str, str],
                 inputs: dict, out: Path, trace=True, extra=(), image=sandbox.IMAGE) -> dict:
        st = self.state(sid)
        base = str(st.base)

        def m(p):
            return sandbox.STATE + str(p)[len(base):] if str(p).startswith(base) else str(p)
        t = st.spec.task(task)
        job = {"state": st.name, "task": task, "replicate": seed, "seed": t.replicates.seed_base + seed, "fn": t.fn,
               "config": st.task_config(task), "roots": {k: m(v) for k, v in st.roots.items() if k != "harness"},
               "harness_dir": m(st.roots["harness"]),
               "data_roots": {k: next((a for a, r in self.data_mounts(sid).items() if r == str(v)), m(v))
                              for k, v in st.data_roots.items()},
               "inputs": inputs, "device": t.device, "out_dir": f"{sandbox.OUT}/artifacts", "cwd": sandbox.STATE}
        gpu = os.environ.get("TK_GPU", "1") if t.device == "gpu" else ""
        env = {"CUDA_VISIBLE_DEVICES": "0" if gpu else ""}
        if t.device != "gpu":
            env.update({v: "1" for v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")})
        mounts = [(state_tree, sandbox.STATE, "ro"), (env_tree, self.env_root, "ro"),
                  *[(r, a, "ro") for a, r in data.items()], *extra]
        return sandbox.run(job, mounts, self.python, out, env, t.timeout, trace, image, gpu)

    def env_rel(self, tr: Trace) -> tuple[set[str], set[str], set[str]]:
        """(content reads, metadata reads, directories) of a trace inside the interpreter environment."""
        return tuple(_rel(s, self.env_root) for s in (tr.reads, tr.stats, tr.dirs))


def _rel(paths, root) -> set[str]:
    r = root.rstrip("/") + "/"
    return {p[len(r):] for p in paths if p.startswith(r)}


def outputs_of(outputs: dict, out: Path) -> dict:
    """Outputs with artifact paths replaced by content digests (NaN-safe JSON round trip)."""
    def norm(v):
        if isinstance(v, dict):
            return {k: norm(x) for k, x in v.items()}
        if isinstance(v, list):
            return [norm(x) for x in v]
        if isinstance(v, str) and v.startswith(sandbox.OUT + "/artifacts"):
            p = out / v[len(sandbox.OUT) + 1:]
            return "sha256:" + package.digest(p) if p.is_file() else v
        return v
    return json.loads(json.dumps(norm(outputs), default=str))


def differing(a: dict, b: dict) -> set[str]:
    return {k for k in set(a) | set(b) if a.get(k, "<none>") != b.get(k, "<none>")
            and not (a.get(k) != a.get(k) and b.get(k) != b.get(k))}
