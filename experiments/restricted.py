"""TK10 (D141): packages without the files that a third party may not redistribute, completed from their public sources.

usage: restricted.py [CASE...]
"""
import importlib.metadata as md
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from kit import HDD, RES, ROOT, UPSTREAM, _rel, case_meta, differing, outputs_of, package, sandbox
from run import Exp

DL = HDD / "wheels"
CASES = ["omeragic", "petcu", "camara", "airbench", "casco"]
CAP = 400


def proprietary(env_root):
    out = {}
    for sp in Path(env_root).glob("lib/python3*/site-packages"):
        for d in md.distributions(path=[str(sp)]):
            lic = (d.metadata.get("License") or "")[:200] + " ".join(x for x in d.metadata.get_all("Classifier") or [] if "License" in x)
            if "ropriet" in lic:
                out[d.metadata["Name"], d.version] = {str(Path(d.locate_file(f)))[len(env_root) + 1:] for f in d.files or [] if ".dist-info/" not in str(f)}
    return out


class Source:
    """The public origin of the dropped files: the repository at its commit, and wheels from the package index."""

    def __init__(self, x, prop):
        m = case_meta(x.case)
        self.repo, self.commit = UPSTREAM / m["upstream_dir"], str(m["reference_commit"])
        self.owner = {f: k for k, fs in prop.items() for f in fs}
        self.zip = {}

    def get(self, kind, rel) -> bytes:
        if kind == "s":
            return subprocess.run(["git", "-C", str(self.repo), "show", f"{self.commit}:{rel[len('upstream/'):]}"], check=True, capture_output=True).stdout
        n, v = self.owner[rel]
        if (n, v) not in self.zip:
            d = DL / f"{n}-{v}"
            if not list(d.glob("*.whl")):
                subprocess.run([sys.executable, "-m", "pip", "download", "-q", "--no-deps", "--only-binary", ":all:", "-d", str(d), f"{n}=={v}"], check=True)
            self.zip[n, v] = zipfile.ZipFile(next(d.glob("*.whl")))
        return self.zip[n, v].read(rel.split("site-packages/", 1)[1])


def main(case):
    x = Exp(case, 1)
    C = x.C
    prop = proprietary(C.env_root)
    lic = [p for p in (C.state("ref").base / "upstream").iterdir() if any(w in p.name.lower() for w in ("licen", "copying"))]
    ent = x.ent("ref")
    dropS = set() if lic else {f for f, e in ent.items() if e[0] == "f" and f.startswith("upstream/")}
    dropE = set().union(*prop.values()) & {f for f, e in C.env_entries.items() if e[0] == "f"} if prop else set()
    base = C.state("ref").base
    src, rows = Source(x, prop), []
    for t in x.ref_tasks():
        full, again = x.execute("ref", t), x.execute("ref", t, rep=1)
        tr = x.trace(full)
        need = {("s", f) for f in _rel(tr.reads, sandbox.STATE) & dropS} | {("e", f) for f in _rel(tr.reads, C.env_root) & dropE}
        spec = C.state("ref").spec
        inputs, extra = {}, []
        for n in spec.task(t).needs:
            up = x.execute("ref", n)
            inputs[n] = json.loads(json.dumps(up["raw"]).replace(sandbox.OUT + "/artifacts", f"/tk/in/{n}"))
            extra.append((str(C.work / "runs" / up["key"] / "artifacts"), f"/tk/in/{n}", "ro"))
        for policy in ("first", "all"):
            have, rounds, verified, first_flags = set(), 0, 0, None
            w = HDD / "restricted" / case / t / policy
            subprocess.run(["chmod", "-R", "u+rwX", str(w)], capture_output=True)
            shutil.rmtree(w, ignore_errors=True)
            w.mkdir(parents=True)
            # trees: shipped files are links; obtained files are written from the public source after their digest was checked
            keepS = {f for f, e in ent.items() if e[0] == "f"} - dropS
            package.build(base, w / "s", keepS, "shadow", ent)
            envdir = C.env_root
            if dropE:
                envdir = str(C.fast / f"restricted-{policy}")
                subprocess.run(["chmod", "-R", "u+rwX", envdir], capture_output=True)
                shutil.rmtree(envdir, ignore_errors=True)
                package.build(C.env_root, envdir, {f for f, e in C.env_entries.items() if e[0] == "f"} - dropE, "shadow", C.env_entries)
            while True:
                r = C.run_task("ref", t, 0, str(w / "s"), envdir, C.data_mounts("ref"), inputs, w / "out", extra=extra)
                fl = sandbox.flagged(r["trace"])
                asked = [p for p in r["trace"].refusals if p in fl]
                names = []
                for p in (r["trace"].original(q) for q in asked):
                    k = ("s", p[len(sandbox.STATE) + 1:]) if p.startswith(sandbox.STATE + "/") else ("e", p[len(C.env_root) + 1:]) if p.startswith(C.env_root + "/") else None
                    if k and k not in have and k not in names:
                        names.append(k)
                first_flags = first_flags if first_flags is not None else len(names)
                if not names or rounds >= CAP:
                    break
                rounds += 1
                for kind, rel in names[:1] if policy == "first" else names:
                    b = src.get(kind, rel)
                    dst = Path(w / "s" if kind == "s" else envdir) / rel
                    ref = (base if kind == "s" else Path(C.env_root)) / rel
                    st = ref.stat()
                    dst.unlink()
                    dst.write_bytes(b)
                    dst.chmod(st.st_mode & 0o777)
                    import os
                    os.utime(dst, ns=(st.st_mtime_ns, st.st_mtime_ns))
                    assert package.digest(dst) == package.digest(ref), rel  # the manifest's digest
                    verified += 1
                    have.add((kind, rel))
            o = outputs_of(r["outputs"], w / "out")
            un = differing(full["outputs"], again["outputs"])
            d = differing(full["outputs"], o) - un if r["status"] == "ok" else None
            rows.append({"case": case, "task": t, "policy": policy, "dropped": len(dropS) + len(dropE), "needed": len(need), "requested": len(have),
                         "needless": len(have - need), "missing": len(need - have), "rounds": rounds, "verified": verified, "status": r["status"],
                         "flags": len(fl), "n_differ": None if d is None else len(d), "stable": len(set(full["outputs"]) - un),
                         "dropped_bytes": sum(ent[f][1] for f in dropS) + sum(C.env_entries[f][1] for f in dropE), "no_licence": not lic, "proprietary": sorted(a for a, _ in prop)})
            print(rows[-1], flush=True)
            subprocess.run(["chmod", "-R", "u+rwX", str(w)])
            shutil.rmtree(w)
    p = RES / "restricted" / f"{case}.jsonl"
    p.parent.mkdir(exist_ok=True)
    p.write_text("".join(json.dumps(r) + "\n" for r in rows))


for c in sys.argv[1:] or CASES:
    main(c)
