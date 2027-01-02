"""The complete CRAN snapshot as one library (binary builds of 15 October 2024).  Resumable; packages of the earlier study are hard-linked.

usage: fetch.py [--jobs 32]     -> workdir census/lib, census/fetch.jsonl (one status per package).  Exit status 1 if a download failed for another reason than that no binary is served.
Packages that the frame needs come first, in the order of the frame, so that every prefix of the frame can be used early.
"""
import argparse
import http.client
import io
import json
import os
import shutil
import socket
import sys
import tarfile
import threading
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cran"))
import study as cran  # noqa: E402

OLD, W = cran.W, Path(os.environ.get("CENSUS_WORK") or cran.workdir("census"))
LIB, LOG = W / "lib", W / "fetch.jsonl"
UA = {"User-Agent": "R/4.4.1 R (4.4.1 x86_64-pc-linux-gnu x86_64 linux-gnu)"}  # selects the binary builds
LOCK = threading.Lock()
LOCAL = threading.local()  # one kept connection per thread and host
_resolve, _names = socket.getaddrinfo, {}


def _cached(host, port, *a, **k):  # the resolver of this machine often needs seconds
    for i in range(8):
        try:
            if (host, port) not in _names:
                _names[host, port] = _resolve(host, port, socket.AF_INET, socket.SOCK_STREAM)
            return _names[host, port]
        except socket.gaierror:
            time.sleep(2 * i + 1)
    raise OSError("name resolution")


socket.getaddrinfo = _cached


def fetch(url):
    """(status, body), following redirects over kept connections."""
    pool = LOCAL.__dict__.setdefault("pool", {})
    for _ in range(5):
        u = urllib.parse.urlsplit(url)
        c = pool.get(u.netloc) or pool.setdefault(u.netloc, http.client.HTTPSConnection(u.netloc, timeout=40))
        try:
            c.request("GET", u.path + ("?" + u.query if u.query else ""), headers=UA)
            a = c.getresponse()
            b = a.read()
        except Exception:
            c.close()
            pool.pop(u.netloc, None)
            raise
        if a.status in (301, 302, 303, 307, 308):
            url = urllib.parse.urljoin(url, a.headers["Location"])
            continue
        return a.status, b
    raise OSError("too many redirects")


def get(p, version):
    if (LIB / p / "DESCRIPTION").exists():
        return "present"
    if (OLD / "lib" / p / "Meta/package.rds").exists():
        t = LIB / f".{p}.tmp"
        shutil.rmtree(t, ignore_errors=True)
        shutil.copytree(OLD / "lib" / p, t, copy_function=os.link, symlinks=True)
        t.rename(LIB / p)
        return "linked"
    err = ""
    for k in range(6):
        try:
            st, b = fetch(f"{cran.REPO}/src/contrib/{p}_{version}.tar.gz")
            if st in (404, 410):
                return f"HTTP {st}"
            if st != 200:
                raise OSError(f"HTTP {st}")
            t = LIB / f".{p}.tmp"
            shutil.rmtree(t, ignore_errors=True)
            with tarfile.open(fileobj=io.BytesIO(b)) as z:
                if f"{p}/Meta/package.rds" not in z.getnames():
                    return "source only"
                z.extractall(t, filter="data")
            (t / p).rename(LIB / p)
            shutil.rmtree(t)
            return "ok"
        except (OSError, EOFError, tarfile.TarError, http.client.HTTPException) as e:
            err = "failed " + repr(e)[:80]
        time.sleep(3 * (k + 1))
    return err


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--jobs", type=int, default=32)
    a = a.parse_args()
    LIB.mkdir(parents=True, exist_ok=True)
    ix = cran.index()
    done = {r["package"]: r["status"] for r in map(json.loads, open(LOG))} if LOG.exists() else {}
    order = {}
    for n in cran.sample(ix, 0, False)[0]:
        for p in sorted(cran.closure(ix, [n]) | cran.closure(ix, ix[n]["sug"])):
            order.setdefault(p)
    order.update(dict.fromkeys(sorted(ix)))
    todo = [p for p in order if p in ix and p not in cran.BASE and (p not in done or done[p].startswith("failed"))]
    print("packages", len(ix), "to do", len(todo), flush=True)
    n = [0]

    def f(p):
        s = get(p, ix[p]["version"])
        with LOCK, open(LOG, "a") as h:
            h.write(json.dumps({"package": p, "version": ix[p]["version"], "status": s}) + "\n")
            n[0] += 1
            if n[0] % 500 == 0:
                print(n[0], "of", len(todo), flush=True)
        return s
    with ThreadPoolExecutor(a.jobs) as ex:
        r = list(ex.map(f, todo))
    lost = sum(s.startswith("failed") for s in r)
    print("DONE failed", lost, flush=True)
    sys.exit(bool(lost))


if __name__ == "__main__":
    main()
