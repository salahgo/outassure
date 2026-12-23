"""Takeover experiments on the second corpus (protocol D141).  usage: run.py [--dev] [--jobs 10] [ID...]"""
import argparse
import hashlib
import json
import subprocess
import traceback
from concurrent.futures import ThreadPoolExecutor

from jsskit import IMG, RES, JCase, user

MODES = ("shadow", "bare", "dist", "guarded")
REPS, MORE, NEX = 3, 5, 5


class X(JCase):
    def topics(self):
        """Up to five example topics of the published version that complete, in hash order."""
        f = self.d / "topics.json"
        if not f.exists():
            v = self.r["versions"][0][0]
            p = subprocess.run(["docker", "run", "--rm", "--network", "none", "-u", user(), "-v", f"{self.d}/pkg/{v}:/p:ro", IMG, "Rscript", "--vanilla", "-e",
                                f'db <- tools::Rd_db("{self.pkg}", lib.loc="/p"); for (n in names(db)) {{ t <- tempfile(); tools::Rd2ex(db[[n]], t); if (file.exists(t)) cat("TOPIC", sub("[.]Rd$", "", n), "\\n") }}'],
                               capture_output=True, text=True)
            t = sorted((l.split()[1] for l in p.stdout.splitlines() if l.startswith("TOPIC ")), key=lambda t: hashlib.sha256((self.id + t).encode()).hexdigest())
            ok = []
            for x in t[:20]:
                r = self.execute(v, "example:" + x)
                if r["status"] == "ok" and r["wall_s"] < 120 and r["lines"] > 5:
                    ok.append(x)
                if len(ok) == NEX:
                    break
            f.write_text(json.dumps(ok))
        return ["example:" + t for t in json.loads(f.read_text())]

    def stable(self, version, exp, reps):
        """Lines of the complete run and the set of positions all complete runs agree on (None: no stable positions)."""
        o = [self.stdout(self.execute(version, exp, rep=i)) for i in range(reps)]
        if any(self.execute(version, exp, rep=i)["status"] != "ok" for i in range(reps)) or len({len(x) for x in o}) > 1:
            return o[0], None
        return o[0], {i for i in range(len(o[0])) if all(x[i] == o[0][i] for x in o)}

    def compare(self, version, exp, rec):
        def diff(reps):
            ref, st = self.stable(version, exp, reps)
            out = self.stdout(rec)
            if st is None:
                return None, 0
            if len(out) != len(ref):
                return [f"length {len(ref)} -> {len(out)}"], len(st)
            return [f"{i}: {ref[i][:80]!r} -> {out[i][:80]!r}" for i in sorted(st) if out[i] != ref[i]], len(st)
        d, n = diff(REPS)
        first = d
        if d:  # any difference, in any package kind: five more complete runs decide whether the output is stable
            d, n = diff(REPS + MORE)
        return d, n, bool(first)

    def row(self, stage, source, version, exp, mode, traces):
        full = self.execute(version, exp)
        keep_lib, keep_state, dirs = self.kept(traces, mode)
        r = {"case": self.id, "package": self.pkg, "stage": stage, "source": source, "version": version, "exp": exp, "mode": mode, "full_status": full["status"]}
        if full["status"] != "ok":
            return r
        if mode in ("shadow", "guarded"):
            p = self.predict(full, keep_lib, keep_state)
            r.update(n_predicted=len(p), predicted=p[:10])
        rec = self.execute(version, exp, keep_lib, keep_state, mode, dirs)
        r.update(key=rec["key"], status=rec["status"], n_flags=len(rec["flags"]), flags=rec["flags"][:10], stderr=(rec["stderr"] or "")[-200:])
        if rec["status"] == "ok":
            d, n, first = self.compare(version, exp, rec)
            r.update(stable=n, differ=None if d is None else d[:5], n_differ=None if d is None else len(d), differed_from_three=first)
        return r

    def all(self, jobs):
        h, later = self.r["versions"][0][0], [v[0] for v in self.r["versions"][1:]]
        scripts, topics = ["script:" + s for s in self.r["runnable"]], self.topics()
        ex = ThreadPoolExecutor(jobs)
        list(ex.map(lambda a: self.execute(*a[:2], rep=a[2]), [(v, e, i) for v in [h, *later] for e in scripts for i in range(REPS)] +
                    [(h, t, i) for t in topics for i in range(REPS)]))
        T = lambda es: [self.trace(self.execute(h, e)) for e in es]  # noqa: E731
        items = [("reproduce", "scripts", h, e, m, scripts) for e in scripts for m in MODES]
        items += [("continue", "scripts", v, e, m, scripts) for v in later for e in scripts for m in MODES]
        items += [("extend", "scripts", h, t, m, scripts) for t in topics for m in MODES]
        items += [("extend", t, h, e, m, [t]) for t in topics for e in scripts + topics if e != t for m in MODES]

        def f(i):
            try:
                return self.row(*i[:5], T(i[5]))
            except Exception:
                print("EXC", self.id, i[:5], traceback.format_exc()[-800:], flush=True)
        rows = [r for r in ex.map(f, items) if r]
        (RES / "rows").mkdir(exist_ok=True)
        (RES / "rows" / f"{self.id}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        print(self.id, self.pkg, "scripts", len(scripts), "topics", len(topics), "rows", len(rows), "runs", len(self.done), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--dev", action="store_true")
    ap.add_argument("--jobs", type=int, default=10)
    a = ap.parse_args()
    for r in map(json.loads, open(RES / ("enrol_dev.jsonl" if a.dev else "enrol.jsonl"))):
        if r["enrolled"] and (not a.ids or r["id"] in a.ids):
            X(r).all(a.jobs)
