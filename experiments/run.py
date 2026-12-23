"""Takeover experiments on the archived research states (protocol: docs/protocols/D140_takeover_protocol.md).

usage: run.py CASE [--jobs 6] [--stage full,continue,extend,transfer]

full      TK1  every version that ran in the archive is executed completely, twice, in the fresh container
continue  TK2  packages built at a handover version meet the later versions of the real history
extend    TK3  packages built without one experiment, or from one experiment, meet another experiment
transfer  TK1  the package of the reference version runs on a second userland

Each distinct execution is stored once in results/runs/<case>.jsonl; rerunning resumes.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from kit import RES, Case, Trace, _rel, differing, outputs_of, package, sandbox, versions

LONG = 120.0  # seconds; long tasks use the reduced design of the protocol
MODES = ("shadow", "bare", "dist", "guarded")
ALT = "outassure/alt:1"


class Exp:
    def __init__(self, case: str, jobs: int):
        self.C = Case(case)
        self.case, self.jobs = case, jobs
        self.log = RES / "runs" / f"{case}.jsonl"
        self.log.parent.mkdir(parents=True, exist_ok=True)
        self.done: dict[str, dict] = {}
        if self.log.exists():
            for l in open(self.log):
                r = json.loads(l)
                self.done[r["key"]] = r
        self.lk = threading.Lock()
        self.klocks: dict[str, threading.Lock] = {}
        self.vers = [v for v in versions(case) if v["ok"]]
        self.ref_ok = sorted(d.name for d in (Path("results/store") / f"{case}@ref").iterdir()
                             if (d / "r0.json").exists() and json.loads((d / "r0.json").read_text())["status"] == "ok")
        self._ent: dict[str, dict] = {}
        self._tr: dict[str, Trace] = {}

    def ent(self, sid):
        if sid not in self._ent:
            self._ent[sid] = self.C.entries(sid)
        return self._ent[sid]

    # -- one execution --------------------------------------------------------------
    def execute(self, sid: str, task: str, dropped=frozenset(), mode="full", env=None, data=None, dirs=frozenset(), rep=0,
                image=sandbox.IMAGE) -> dict:
        """env: None or (keep, dirs); data: None or {target: (keep, dirs)}."""
        C = self.C
        fmode = "shadow" if mode in ("shadow", "guarded") else "bare"
        key = hashlib.sha256(json.dumps(
            [sid, task, sorted(dropped), fmode if (dropped or env or data) else "full",
             None if env is None else [sorted(env[0]), sorted(env[1]) if fmode == "bare" else []],
             None if data is None else {k: [sorted(v[0]), sorted(v[1]) if fmode == "bare" else []]
                                        for k, v in sorted(data.items())}, sorted(dirs) if fmode == "bare" and dropped else [], rep, image]
            + ([2] if fmode == "shadow" and (dropped or env or data) else [])).encode()).hexdigest()[:20]
        with self.lk:
            kl = self.klocks.setdefault(key, threading.Lock())
        with kl:
            if key in self.done:
                return self.done[key]
            st = C.state(sid)
            inputs, extra = {}, []
            for n in st.spec.task(task).needs:
                up = self.execute(sid, n)
                if up["status"] != "ok":
                    return {"key": key, "status": "blocked", "outputs": {}, "flags": [], "sid": sid, "task": task}
                src = f"/tk/in/{n}"
                inputs[n] = json.loads(json.dumps(up["raw"]).replace(sandbox.OUT + "/artifacts", src))
                extra.append((str(C.work / "runs" / up["key"] / "artifacts"), src, "ro"))
            tree = C.state_tree(sid, set(dropped), fmode, dirs)
            et, _ = C.env_tree(*(env and (env[0], fmode, env[1]) or (None, "full")))
            dm = C.data_mounts(sid)
            if data is not None:
                dm = {a: C.data_tree(a, data[a][0], fmode, data[a][1]) for a in dm}
            out = C.work / "runs" / key
            r = C.run_task(sid, task, 0, tree, et, dm, inputs, out, extra=extra, image=image)
            tr = r["trace"]
            roots = [sandbox.STATE, C.env_root, *C.data_mounts(sid)]
            with gzip.open(out / "trace.json.gz", "wt") as f:
                json.dump({k: ([p for p in v if p.startswith(tuple(x + "/" for x in roots)) or p in roots]
                               if isinstance(v, list) and k not in ("network", "denied") else v) for k, v in tr.to_json().items()}, f)
            rec = {"key": key, "case": self.case, "sid": sid, "task": task, "mode": fmode if (dropped or env or data)
                   else "full", "rep": rep, "image": image, "n_dropped_state": len(dropped), "monitor": 2, "status": r["status"],
                   "outputs": outputs_of(r["outputs"], out), "raw": r["outputs"], "wall_s": round(r["wall_s"], 3),
                   "flags": sandbox.flagged(tr), "network": sorted(tr.network)[:5],
                   "error": (r["error"] or "")[-600:] if r["status"] != "ok" else None,
                   "time": time.strftime("%Y-%m-%dT%H:%M:%S")}
            with self.lk:
                with open(self.log, "a") as f:
                    f.write(json.dumps(rec) + "\n")
                self.done[key] = rec
            return rec

    def trace(self, rec) -> Trace:
        if rec["key"] not in self._tr:
            self._tr[rec["key"]] = self._load_trace(rec)
        return self._tr[rec["key"]]

    def _load_trace(self, rec) -> Trace:
        with gzip.open(self.C.work / "runs" / rec["key"] / "trace.json.gz", "rt") as f:
            return Trace.from_json(json.load(f))

    def pmap(self, fn, items):
        def g(x):
            try:
                return fn(x)
            except Exception:
                print("EXC", x if not isinstance(x, dict) else "", traceback.format_exc()[-1500:], flush=True)
        with ThreadPoolExecutor(self.jobs) as ex:
            return list(ex.map(g, items))

    # -- packages ---------------------------------------------------------------------
    def dists(self, env_reads: set[str]) -> set[str]:
        """Files of every distribution that was read, and of its installed requirements ("pin what is imported")."""
        import importlib.metadata as md
        import re
        if not hasattr(self, "_dists"):
            sp = [p for p in Path(self.C.env_root).glob("lib/python3*/site-packages")]
            self._dists, self._owner = {}, {}
            for d in md.distributions(path=[str(p) for p in sp]):
                n = re.sub(r"[-_.]+", "-", d.metadata["Name"] or "").lower()
                fs = set()
                for f in d.files or []:
                    p = Path(d.locate_file(f)).resolve() if ".." in str(f) else Path(d.locate_file(f))
                    if str(p).startswith(self.C.env_root + "/"):
                        fs.add(str(p)[len(self.C.env_root) + 1:])
                req = {re.sub(r"[-_.]+", "-", re.match(r"[\w.\-]+", q).group(0)).lower()
                       for q in d.requires or [] if "extra ==" not in q}
                self._dists[n] = (fs, req)
                for f in fs:
                    self._owner[f] = n
        import re as _re
        tag = _re.compile(r"__pycache__/(.+?)\.cpython-\d+(?:\.opt-\d)?\.pyc$")
        want = {self._owner.get(f) or self._owner.get(tag.sub(r"\1.py", f)) for f in env_reads
                if ".dist-info/" not in f and ".egg-info" not in f} - {None}  # metadata scans are not use (D140 A6)
        todo = list(want)
        while todo:
            for q in self._dists[todo.pop()][1]:
                if q in self._dists and q not in want:
                    want.add(q)
                    todo.append(q)
        absent = {f for n, (fs, _) in self._dists.items() if n not in want for f in fs}
        absent |= {f for f in self.C.env_entries if (self._owner.get(tag.sub(r"\1.py", f)) or "") not in want
                   and tag.search(f) and self._owner.get(tag.sub(r"\1.py", f))}
        return {f for f, e in self.C.env_entries.items() if e[0] == "f"} - absent

    def with_bytecode(self, keep: set[str]) -> frozenset[str]:
        if not hasattr(self, "_pyc"):
            self._pyc = {}
            for f in self.C.env_entries:
                if f.endswith(".pyc") and "__pycache__/" in f:
                    d, b = f.split("__pycache__/", 1)
                    self._pyc.setdefault(d + b.split(".cpython-")[0] + ".py", []).append(f)
        return frozenset(keep | {c for f in keep for c in self._pyc.get(f, ())})

    def package(self, sid: str, tasks) -> dict:
        """Union of the complete runs' traces of ``tasks`` at ``sid`` (plus the tasks they need)."""
        spec = self.C.state(sid).spec
        todo, seen = list(tasks), set()
        while todo:
            t = todo.pop()
            if t not in seen:
                seen.add(t)
                todo += spec.task(t).needs
        P = {k: set() for k in ("sr", "ss", "sd", "er", "es", "ed")}
        D = {a: (set(), set(), set()) for a in self.C.data_mounts(sid)}
        for t in sorted(seen):
            tr = self.trace(self.execute(sid, t))
            for k, s in (("r", tr.reads), ("s", tr.stats), ("d", tr.dirs)):
                P["s" + k] |= _rel(s, sandbox.STATE)
                P["e" + k] |= _rel(s, self.C.env_root)
            for a in D:
                for i, s in enumerate((tr.reads, tr.stats, tr.dirs)):
                    D[a][i].update(_rel(s, a))
        return {"P": P, "D": D, "tasks": sorted(seen)}

    def apply(self, pk: dict, h: str, k: str, mode: str):
        """Arguments of ``execute`` for the package of version ``h`` edited to version ``k``."""
        P, D = pk["P"], pk["D"]
        eh, ek = self.ent(h), self.ent(k)
        same = {f for f, e in ek.items() if e[0] == "f" and f in eh and eh[f][0] == "f"
                and (h == k or self.C.file_digest(h, f, eh[f]) == self.C.file_digest(k, f, e))}
        if mode == "dist":  # whole repository and data, only the distributions in use
            return dict(dropped=frozenset(), env=(self.dists(P["er"]), P["es"] | P["ed"]), data=None)
        # both trace packages ship the same files: every file opened or probed, and the bytecode of shipped modules
        if mode == "guarded":  # the pinned files and all distribution metadata, shadows for the rest (D140 A7)
            meta = {f for f, e in self.C.env_entries.items() if e[0] == "f" and ".dist-info/" in f}
            return dict(dropped=frozenset(), env=(self.with_bytecode(self.dists(P["er"]) | meta), P["es"] | P["ed"]), data=None)
        kept = P["sr"] | P["ss"]
        env = (self.with_bytecode(P["er"] | P["es"]), P["es"] | P["ed"])
        data = {a: (r | s, s | d) for a, (r, s, d) in D.items()} or None
        return dict(dropped=frozenset(same - kept), env=env, data=data, dirs=frozenset(P["ss"] | P["sd"]))

    def predict(self, args: dict, full: dict) -> list[str]:
        """Dropped files the complete run reads: non-empty iff the shadow package must flag (Theorem 1)."""
        tr = self.trace(full)
        p = sorted(_rel(tr.reads, sandbox.STATE) & args["dropped"])
        files = {f for f, e in self.C.env_entries.items() if e[0] == "f"}
        p += sorted((_rel(tr.reads, self.C.env_root) & files) - args["env"][0])
        for a, (keep, _) in (args["data"] or {}).items():
            p += sorted(_rel(tr.reads, a) - keep)
        return p

    # -- stages ---------------------------------------------------------------------------
    def tasks_at(self, v):
        spec = self.C.state(v["id"]).spec
        return [t for t in v["ok"] if "docker" not in json.dumps(self.opaque(v["id"], t))
                and t in {x.id for x in spec.tasks}]

    def opaque(self, sid, t):
        p = Path("results/store") / f"{self.case}@{sid}" / t / "r0.json"
        return (json.loads(p.read_text()).get("raw") or {}).get("opaque") or []

    def full(self):
        items = [("ref", t, r) for t in self.ref_tasks() for r in (0, 1)]
        items += [(v["id"], t, r) for v in self.vers for t in self.tasks_at(v) for r in (0, 1)]
        self.pmap(lambda x: self.execute(x[0], x[1], rep=x[2]), items)

    def ref_tasks(self):
        return [t for t in self.ref_ok if "docker" not in json.dumps(self.opaque("ref", t))]

    def wall(self, sid, t):
        return self.execute(sid, t)["wall_s"]

    def evaluate(self, stage, h, k, task, mode, args, pk_tasks, run=True) -> dict:
        full, again = self.execute(k, task), self.execute(k, task, rep=1)
        row = {"stage": stage, "case": self.case, "handover": h, "version": k, "task": task, "mode": mode,
               "package_tasks": pk_tasks, "full_status": full["status"], "dropped_state": len(args["dropped"]),
               "predicted": self.predict(args, full)[:20] if mode in ("shadow", "guarded") and full["status"] == "ok" else None}
        if full["status"] != "ok" or not run:
            return row
        unstable = differing(full["outputs"], again["outputs"])
        r = self.execute(k, task, mode=mode, **args)
        d = differing(full["outputs"], r["outputs"]) - unstable if r["status"] == "ok" else set()
        row.update(key=r["key"], full_key=full["key"], status=r["status"], flags=r["flags"][:20],
                   n_flags=len(r["flags"]), stable=len(set(full["outputs"]) - unstable), unstable=len(unstable),
                   differ=sorted(d)[:10], n_differ=len(d), error=(r.get("error") or "")[-200:] or None)
        return row

    def save(self, stage, rows):
        p = RES / stage / f"{self.case}.jsonl"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("".join(json.dumps(r) + "\n" for r in rows if r))
        print(self.case, stage, len(rows), flush=True)

    def cont(self):
        vs = [v for v in self.vers if self.tasks_at(v)]
        n = len(vs)
        hs = sorted({int(q * n) for q in (0, .25, .5, .75)}) if n > 1 else []
        items = []
        for i in [i for i in hs if i < n - 1 or n == 1]:
            h = vs[i]
            pk = self.package(h["id"], self.tasks_at(h))
            for v in vs[i + 1:]:
                args = {m: self.apply(pk, h["id"], v["id"], m) for m in MODES}
                for t in self.tasks_at(v):
                    long = self.wall(v["id"], t) > LONG
                    for m in MODES:
                        run = not long or (i == hs[0] and v is vs[-1])
                        items.append(("continue", h["id"], v["id"], t, m, args[m], pk["tasks"], run))
        self.save("continue", self.pmap(lambda x: self.evaluate(*x), items))

    def extend(self):
        ts = self.ref_tasks()
        items = []
        spec = self.C.state("ref").spec
        for t in ts:
            sets = [("reproduce", [t])]
            if len(ts) > 1:
                others = [x for x in ts if x != t and t not in self.closure(spec, x)]
                if others:
                    sets.append(("leave-one-out", others))
                    sets += [("one-to-one", [x]) for x in others]
            long = self.wall("ref", t) > LONG
            for kind, src in sets:
                pk = self.package("ref", src)
                for m in MODES:
                    items.append((kind, "ref", "ref", t, m, self.apply(pk, "ref", "ref", m), pk["tasks"],
                                  not long or kind == "reproduce" or (kind == "leave-one-out" and t == ts[0])))
        self.save("extend", self.pmap(lambda x: self.evaluate(*x), items))

    @staticmethod
    def closure(spec, t):
        out, todo = set(), [t]
        while todo:
            x = todo.pop()
            if x not in out:
                out.add(x)
                todo += spec.task(x).needs
        return out

    def complete(self, cap=60, max_wall=20.0):
        """D140 A2: a flagged package asks the original for the files it named, until the run is served."""
        rows = [json.loads(l) for l in open(RES / "extend" / f"{self.case}.jsonl")]
        rows = [r for r in rows if r["mode"] == "shadow" and r["stage"] in ("one-to-one", "leave-one-out")
                and r.get("n_flags") and self.wall("ref", r["task"]) <= max_wall]

        def f(r):
            pk = self.package("ref", r["package_tasks"])
            rec, asked = self.done[r["key"]], []
            a = self.apply(pk, "ref", "ref", "shadow")
            full, again = self.execute("ref", r["task"]), self.execute("ref", r["task"], rep=1)
            for n in range(cap):
                if not rec["flags"]:
                    break
                new = [p for p in self.resolve(rec["flags"], a) if p not in asked]
                if not new:
                    break
                asked += new
                P, D = pk["P"], pk["D"]
                P["sr"] |= _rel(new, sandbox.STATE)
                P["er"] |= _rel(new, self.C.env_root)
                for a in D:
                    D[a][0].update(_rel(new, a))
                a = self.apply(pk, "ref", "ref", "shadow")
                rec = self.execute("ref", r["task"], mode="shadow", **a)
            d = differing(full["outputs"], rec["outputs"]) - differing(full["outputs"], again["outputs"])
            return {"case": self.case, "stage": r["stage"], "task": r["task"], "package_tasks": r["package_tasks"],
                    "rounds": n, "asked": len(asked), "status": rec["status"], "flags": len(rec["flags"]),
                    "n_differ": len(d) if rec["status"] == "ok" else None, "needed": len(r["predicted"])}
        self.save("complete", self.pmap(f, rows))

    def resolve(self, flags, a):
        """Names of dropped files behind flags; an alias outside the package is matched by its longest path suffix."""
        roots = (sandbox.STATE + "/", self.C.env_root + "/", *(d + "/" for d in self.C.data_mounts("ref")))
        out = []
        for p in flags:
            if p.startswith(roots):
                out.append(p)
                continue
            parts = p.strip("/").split("/")
            for i in range(len(parts)):
                hit = [f for f in a["dropped"] if ("/" + f).endswith("/" + "/".join(parts[i:]))]
                if hit:
                    out += [f"{sandbox.STATE}/{f}" for f in hit]
                    break
        return out

    def transfer(self):
        def f(t):
            pk = self.package("ref", self.ref_tasks())
            a = self.apply(pk, "ref", "ref", "shadow")
            full, again = self.execute("ref", t), self.execute("ref", t, rep=1)
            r = self.execute("ref", t, mode="shadow", image=ALT, **a)
            un = differing(full["outputs"], again["outputs"])
            d = differing(full["outputs"], r["outputs"]) - un
            stored = json.loads((Path("results/store") / f"{self.case}@ref" / t / "r0.json").read_text())["outputs"]
            sd = differing(full["outputs"], json.loads(json.dumps(stored)))
            sd = {x for x in sd if "/artifacts_r" not in str(stored.get(x))} - un
            return {"case": self.case, "task": t, "status": r["status"], "n_flags": len(r["flags"]),
                    "flags": r["flags"][:10], "n_outputs": len(full["outputs"]), "unstable": len(un),
                    "n_differ": len(d), "differ": sorted(d)[:10], "archive_differ": len(sd),
                    "archive_list": sorted(sd)[:10], "max_rel": maxrel(full["outputs"], r["outputs"], d),
                    "error": r.get("error")}
        self.save("transfer", self.pmap(f, self.ref_tasks()))


def maxrel(a, b, keys):
    v = [abs(a[k] - b[k]) / max(abs(a[k]), 1e-300) for k in keys
         if isinstance(a.get(k), (int, float)) and isinstance(b.get(k), (int, float))]
    return max(v) if v else None


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("case")
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--stage", default="full,extend,continue,transfer")
    a = ap.parse_args()
    x = Exp(a.case, a.jobs)
    for s in a.stage.split(","):
        t0 = time.time()
        getattr(x, {"continue": "cont"}.get(s, s))()
        print(a.case, s, "done", round(time.time() - t0), "s", flush=True)
    sys.exit(0)
