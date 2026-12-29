"""Enrol articles of the second corpus in the frame's hash order (protocol D141).

An article is enrolled if every step succeeds; the first failing step is recorded as the reason of exclusion.
usage: enrol.py TARGET [--dev]
"""
from __future__ import annotations

import datetime
import gzip
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from outassure import user, workdir  # noqa: E402

RES = ROOT / "results/jss"
W = workdir("jss")
IMG = "outassure/r:1"
SNAP = "2024-10-15"
REPO = f"https://packagemanager.posit.co/cran/__linux__/jammy/{SNAP}"
LIMIT = 600


class Exclude(Exception):
    pass


def fetch(url, dst: Path):
    if not dst.exists():
        import fcntl
        W.mkdir(parents=True, exist_ok=True)
        with open(W / "fetch.lock", "w") as lk:  # one request at a time over all workers, at most one every four seconds
            fcntl.flock(lk, fcntl.LOCK_EX)
            for i in range(8):
                try:
                    r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "corpus-frame/1.0"}), timeout=180)
                    break
                except urllib.error.HTTPError as e:
                    if e.code in (404, 410):
                        raise
                    time.sleep(30 * (i + 1))
                except OSError:
                    time.sleep(30 * (i + 1))
            else:
                raise RuntimeError("network")
            time.sleep(4)
        name = re.search(r'filename="?([^";]+)', r.headers.get("Content-Disposition", "") or "")
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(r.read())
        dst.with_suffix(dst.suffix + ".name").write_text(name[1] if name else "")
        time.sleep(0.5)
    n = dst.with_suffix(dst.suffix + ".name")
    return n.read_text() if n.exists() else ""


def r(code: str, lib: Path, mounts=(), net=True, timeout=5400, cwd="/tmp"):
    """Run R code in the image; packages are installed into ``lib``."""
    cmd = ["docker", "run", "--rm", "-u", user(), "--tmpfs", "/tmp:exec", "-e", "HOME=/tmp", "-e", "R_LIBS=/tk/lib", "-e", "MAKEFLAGS=-j4",
           "-v", f"{lib}:/tk/lib", "-w", cwd] + ([] if net else ["--network", "none"])
    for a, b in mounts:
        cmd += ["-v", f"{a}:{b}"]
    return subprocess.run([*cmd, IMG, "Rscript", "--vanilla", "-e", code], capture_output=True, text=True, timeout=timeout, errors="replace")


def archive_versions(pkg):
    """[(version, date, url)] of all CRAN versions, oldest first, up to the snapshot."""
    import html
    out = []
    for base in (f"https://cran.r-project.org/src/contrib/Archive/{pkg}/",):
        try:
            t = urllib.request.urlopen(base, timeout=60).read().decode()
        except Exception:
            t = ""
        for m in re.finditer(r'href="(%s_([^"]+)\.tar\.gz)".*?(\d{4}-\d\d-\d\d)' % re.escape(pkg), t):
            out.append((m[2], m[3], base + m[1]))
    try:  # current version
        t = html.unescape(re.sub(r"<[^>]*>", " ", urllib.request.urlopen(f"https://cran.r-project.org/web/packages/{pkg}/index.html", timeout=60).read().decode()))
        v, d = re.search(r"Version:\s+(\S+)", t), re.search(r"Published:\s+(\d{4}-\d\d-\d\d)", t)
        if v and d:
            out.append((v[1], d[1], f"https://cran.r-project.org/src/contrib/{pkg}_{v[1]}.tar.gz"))
    except Exception:
        pass
    return sorted({o for o in out if o[1] <= SNAP}, key=lambda o: o[1])


def enrol(a: dict) -> dict:
    d = W / "cases" / a["id"]
    code = [f for f in a["files"] if re.search(r"replication", f[0], re.I)]
    if not code:
        raise Exclude("1 no replication material")
    state = d / "state"
    shutil.rmtree(state, ignore_errors=True)
    state.mkdir(parents=True)
    names = []
    for i, (lab, url) in enumerate(a["files"]):
        if lab == "Paper" or "package" in lab.lower() or "software" in lab.lower():
            continue
        g = url.rsplit("/", 1)[1]
        raw = d / "dl" / g
        n = Path(fetch(f"https://www.jstatsoft.org/index.php/jss/article/download/{a['id']}/{g}", raw) or f"file{i}").name
        n = re.sub(r"^\d+-[^-]*-\d+-\d+-\d+-\d+-", "", n)
        if zipfile.is_zipfile(raw):
            with zipfile.ZipFile(raw) as z:
                z.extractall(state)
        elif tarfile.is_tarfile(raw):
            with tarfile.open(raw) as z:
                z.extractall(state, filter="data")
        else:
            shutil.copy(raw, state / n)
        names.append(n)
    for p in list(state.rglob("*")):
        if p.name in ("__MACOSX", ".DS_Store"):
            shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink(missing_ok=True)
    scripts = sorted((p for p in state.rglob("*") if p.suffix.lower() == ".r" and p.is_file()), key=lambda p: str(p.relative_to(state)))
    scripts = [str(p.relative_to(state)) for p in scripts]
    if not scripts:
        raise Exclude("1 no R script")
    if sum(p.stat().st_size for p in state.rglob("*") if p.is_file()) > 1 << 30:
        raise Exclude("1 material larger than 1 GB")
    # the package: named in the galley label or loaded by a script and named in the title
    text = "\n".join((state / s).read_text(errors="replace") for s in scripts)
    lab = [m[1] for f in a["files"] for m in [re.search(r"package \(([\w.]+)\)", f[0], re.I)] if m]
    loaded = list(dict.fromkeys(re.findall(r"(?:library|require)\s*\(\s*[\"']?([\w.]+)", text)))
    pkg = next((p for p in lab + [p for p in loaded if p.lower() in re.findall(r"[\w.]+", (a["title"] or "").lower())]), None)
    if not pkg:
        raise Exclude("2 no package identified")
    vs = archive_versions(pkg)
    if not vs:
        raise Exclude("2 package not on CRAN")
    pub = datetime.datetime.strptime(a["date"], "%Y/%m/%d").strftime("%Y-%m-%d")
    before = [v for v in vs if v[1] <= pub]
    if not before:
        raise Exclude("2 no version before publication")
    h = before[-1]
    later = [v for v in vs if v[1] > h[1]]
    if len(later) < 2:
        raise Exclude("3 fewer than two later versions")
    if len(later) > 5:  # evenly spaced, last included
        later = [later[round(i * (len(later) - 1) / 4)] for i in range(5)]
    versions = [h, *later]
    # library: everything the versions and scripts name, with the package's suggestions
    lib = d / "lib"
    lib.mkdir(exist_ok=True)
    need = set(loaded) | set(re.findall(r"\b([A-Za-z][\w.]+)::", text))
    sug = set()
    for v, _, url in versions:
        t = d / "src" / f"{pkg}_{v}.tar.gz"
        fetch(url, t)
        with tarfile.open(t) as z:
            desc = z.extractfile(f"{pkg}/DESCRIPTION").read().decode(errors="replace")
        desc = re.sub(r"\n[ \t]+", " ", desc)
        for f in ("Depends", "Imports", "LinkingTo", "Suggests"):
            m = re.search(rf"^{f}:(.*)$", desc, re.M)
            if m:
                (sug if f == "Suggests" else need).update(x for x in (re.sub(r"[\s(].*", "", y.strip()) for y in m[1].split(",")) if x)
    need -= {pkg, "R"}
    sug -= {pkg, "R"}
    q = lambda s: "c(" + ",".join(json.dumps(x) for x in sorted(s)) + ")"  # noqa: E731
    p = r(f'''options(repos="{REPO}", HTTPUserAgent=sprintf("R/%s R (%s)", getRversion(), paste(getRversion(), R.version["platform"], R.version["arch"], R.version["os"])), timeout=600)
        base <- rownames(installed.packages(priority="high")); ap <- rownames(available.packages())
        w <- setdiff(intersect({q(need | sug)}, ap), base); have <- rownames(installed.packages("/tk/lib"))
        w <- setdiff(w, have); if (length(w)) install.packages(w, lib="/tk/lib", Ncpus=8, quiet=TRUE)
        miss <- setdiff({q(need) if need else 'character()'}, c(base, rownames(installed.packages("/tk/lib")))); cat("MISSING", miss, "\\n")''', lib)
    miss = re.search(r"MISSING(.*)", p.stdout)
    if not miss:
        raise Exclude("4 dependency installation failed: " + p.stderr[-200:])
    ok = []
    for v, date, _ in versions:
        t = d / "pkg" / v
        if not (t / pkg / "DESCRIPTION").exists():
            t.mkdir(parents=True, exist_ok=True)
            p = subprocess.run(["docker", "run", "--rm", "--network", "none", "-u", user(), "--tmpfs", "/tmp:exec", "-e", "HOME=/tmp", "-e", "R_LIBS=/tk/lib",
                                "-e", "MAKEFLAGS=-j8", "-v", f"{lib}:/tk/lib:ro", "-v", f"{t}:/tk/out", "-v", f"{d/'src'}:/tk/src:ro", "-w", "/tmp", IMG,
                                "R", "CMD", "INSTALL", "--no-test-load", "-l", "/tk/out", f"/tk/src/{pkg}_{v}.tar.gz"],
                               capture_output=True, text=True, timeout=3600, errors="replace")
            (t / "install.log").write_text(p.stdout + p.stderr)
        if (t / pkg / "DESCRIPTION").exists():
            ok.append((v, date))
    if (h[0], h[1]) not in ok:
        raise Exclude("4 published version does not install")
    if len(ok) < 3:
        raise Exclude("4 fewer than two later versions install")
    return {"package": pkg, "versions": ok, "scripts": scripts, "missing": miss[1].split(), "published": pub}


def one(i, a):
    import enrol as E
    from jsskit import first_run
    t0 = time.time()
    base = {"order": i, "id": a["id"], "title": a["title"]}
    try:
        rec = {**base, **E.enrol(a)}
        rec.update(first_run(rec))
        rec["enrolled"] = True
    except E.Exclude as e:
        rec = {**base, "enrolled": False, "reason": str(e)}
    except Exception as e:
        rec = {**base, "enrolled": False, "reason": f"9 {type(e).__name__}: {str(e)[:300]}"}
    rec["seconds"] = round(time.time() - t0)
    return rec


def main():
    """Articles are processed in parallel, but enrolled strictly in the frame's order: the first TARGET that pass."""
    from concurrent.futures import ProcessPoolExecutor
    target, dev = int(sys.argv[1]), "--dev" in sys.argv
    frame = [json.loads(l) for l in open(RES / ("frame_dev.jsonl" if dev else "frame.jsonl"))]
    log, work = RES / ("enrol_dev.jsonl" if dev else "enrol.jsonl"), RES / "enrol_work.jsonl"
    done = {r["id"]: r for r in map(json.loads, open(work))} if work.exists() else {}
    with ProcessPoolExecutor(5) as ex:
        nxt, fut = 0, {}
        while True:
            pre = []
            for a in frame:  # contiguous finished prefix
                if a["id"] not in done:
                    break
                pre.append(done[a["id"]])
                if sum(r["enrolled"] for r in pre) == target:
                    break
            if sum(r["enrolled"] for r in pre) >= target or len(pre) == len(frame):
                break
            while nxt < len(frame) and len(fut) < 5:
                a = frame[nxt]
                if a["id"] not in done:
                    fut[a["id"]] = ex.submit(one, nxt, a)
                nxt += 1
            for k in [k for k, f in fut.items() if f.done()]:
                done[k] = fut.pop(k).result()
                with open(work, "a") as f:
                    f.write(json.dumps(done[k]) + "\n")
                r = done[k]
                print(r["order"], r["id"], r.get("package"), r["enrolled"], r.get("reason", "")[:160].replace("\n", " "), r["seconds"], flush=True)
            time.sleep(1)
        log.write_text("".join(json.dumps(r) + "\n" for r in pre))
        print("enrolled", sum(r["enrolled"] for r in pre), "of", len(pre), flush=True)
        ex.shutdown(wait=False, cancel_futures=True)


if __name__ == "__main__":
    main()
