"""Sampling frame of the second corpus: articles of the Journal of Statistical Software with R replication code (protocol D141)."""
import concurrent.futures as cf
import hashlib
import html
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from outassure import workdir  # noqa: E402

W = workdir("jss") / "pages"
W.mkdir(parents=True, exist_ok=True)
OUT = Path(__file__).resolve().parents[2] / "results/jss"


def get(url):
    p = W / (hashlib.sha256(url.encode()).hexdigest()[:20] + ".html")
    if not p.exists():
        for i in range(4):
            try:
                p.write_bytes(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "corpus-frame/1.0"}), timeout=60).read())
                break
            except Exception:
                time.sleep(3 * (i + 1))
        else:
            return ""
        time.sleep(0.3)
    return p.read_text(errors="replace")


def article(a):
    t = get(f"https://www.jstatsoft.org/article/view/{a}")
    g = [(html.unescape(re.sub(r"<[^>]*>|\s+", " ", m[2])).strip(), m[1]) for m in
         re.finditer(r'href="(https://www\.jstatsoft\.org/index\.php/jss/article/view/%s/\d+)"[^>]*>(.*?)</a>' % a, t, re.S)]
    ti = re.search(r'name="citation_title" content="([^"]*)"', t)
    d = re.search(r'name="citation_date" content="([^"]*)"', t)
    return {"id": a, "title": html.unescape(ti[1]) if ti else None, "date": d[1] if d else None, "files": g}


if __name__ == "__main__":
    ids = set()
    for v in (range(80, 88) if "--dev" in sys.argv else range(88, 113)):  # volumes of 2019 and later
        t = get(f"https://www.jstatsoft.org/index.php/jss/issue/view/v{v:03d}")
        ids |= set(re.findall(r"v%03di\d\d" % v, t))
    with cf.ThreadPoolExecutor(3) as ex:
        rows = list(ex.map(article, sorted(ids)))
    rows.sort(key=lambda r: hashlib.sha256(("D141" + r["id"]).encode()).hexdigest())
    (OUT / ("frame_dev.jsonl" if "--dev" in sys.argv else "frame.jsonl")).write_text("".join(json.dumps(r) + "\n" for r in rows))
    print(len(rows), rows[:3])
