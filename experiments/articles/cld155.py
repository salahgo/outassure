"""Tables printed by the package microbenchmark in the PDF files of the articles, with or without the column `cld` (D155 A5, retrospective).  -> results/articles/cld.json

usage: cld155.py      Downloads the PDF files that are missing (at most one request every four seconds) and searches their text; needs PyMuPDF.
"""
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "cran")]
import study as cran  # noqa: E402

W, RES = cran.workdir("articles") / "pdf", cran.ROOT / "results/articles"
COL = ["min", "lq", "mean", "median", "uq", "max", "neval", "cld"]


def fetch(a, url):
    p = W / f"{a}.pdf"
    if not p.exists():
        t0 = time.time()
        q = urllib.request.Request(url.replace("/article/view/", "/article/download/"), headers={"User-Agent": "corpus-frame/1.0"})
        b = urllib.request.urlopen(q, timeout=120).read()
        assert b[:4] == b"%PDF", (a, b[:40])
        p.write_bytes(b)
        time.sleep(max(0, 4 - (time.time() - t0)))
    return p


def tables(p):
    """Headers with lq and uq in the text of a page, the names of the columns there and in continued parts, and the rows below."""
    import fitz
    out = []
    for i, page in enumerate(fitz.open(p), 1):
        x = page.get_text("text", sort=True).splitlines()
        for k, ln in enumerate(x):
            w = ln.split()
            if "lq" in w and "uq" in w:
                body = [y for y in x[k + 1:k + 40] if y.strip()]
                n = next((j for j, y in enumerate(body) if len(re.findall(r"(?<!\S)[\d.,]+(?!\S)", y)) < 3), len(body))
                more = " ".join(" ".join(y.split()) for y in body[n:n + n + 2]) if "neval" not in w or "max" not in w else ""
                out.append({"page": i, "header": " ".join(w), "rows": n, "cld": "cld" in w or bool(re.search(r"\bcld\b", more)), "neval": "neval" in w or bool(re.search(r"\bneval\b", more)), "first": body[0].strip()[:120] if body else ""})
    return out


if __name__ == "__main__":
    W.mkdir(parents=True, exist_ok=True)
    F = [json.loads(x) for x in open(cran.ROOT / "results/jss/frame.jsonl")]
    res, lost = [], []
    for a in F:
        u = [url for lab, url in a["files"] if lab in ("Paper", "[RETRACTED] Paper")]
        try:
            t = tables(fetch(a["id"], u[0]))
        except Exception as e:
            lost.append([a["id"], repr(e)[:160]])
            continue
        if t:
            res.append({"article": a["id"], "tables": t})
            print(a["id"], a["title"][:70], [(q["page"], "cld" if q["cld"] else "no cld", q["rows"]) for q in t], flush=True)
    (RES / "cld.json").write_text(json.dumps({"articles": len(F), "searched": len(F) - len(lost), "lost": lost, "found": res}, indent=1))
    print("searched", len(F) - len(lost), "lost", lost, "with tables", len(res), "with cld", sum(any(q["cld"] for q in r["tables"]) for r in res))
