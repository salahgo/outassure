"""The flowR-based rule of D153 on the scripts of the fourth test (D155).  -> results/articles/flowr.jsonl      usage: flowr155.py [--jobs 8]
Same rule, image and scoring as islands/flowr153.py; the scripts are those that the step runner executed."""
import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE)]
import study155 as T  # noqa: E402

sys.path[:0] = [str(HERE.parent / "islands")]
import flowr153 as f  # noqa: E402

f.F = T.cran.workdir("flowr155")
a = argparse.ArgumentParser()
a.add_argument("--jobs", type=int, default=8)
a = a.parse_args()
for d in ("s", "o"):
    (f.F / d).mkdir(parents=True, exist_ok=True)
rec = [r for r in map(json.loads, open(T.RES / "steps.jsonl")) if r["judged"]]
for r in rec:
    src = (T.W / "articles" / r["article"] / "state" / r["script"]).read_text(errors="replace")
    (f.F / "s" / f"{f.key(r['article'], r['script'])}.R").write_text("options(device.ask.default = FALSE)\nset.seed(1)\n" + src + "\n")
st = f.ranges()


def one(r):
    k, n, ref = f.key(r["article"], r["script"]), len(r["certified"]), {i - 1 for i in r["refused_steps"]}
    out = {"article": r["article"], "script": r["script"]}
    if len(st[k]) != n:
        return {**out, "certified": None, "why": f"{len(st[k])} expressions in the source, {n} steps"}
    try:
        sl = f.slices(k, st[k])
    except Exception as e:  # flowR gives no answer: nothing after the first refusal is certified
        sl, out["why"] = {}, repr(e)[:200]
    first = min(ref, default=n)
    return {**out, "slices": len(sl), "certified": "".join("01"[not r["early"] and (i < first or (i not in ref and i in sl and not ref & set(sl[i])))] for i in range(n))}


with ThreadPoolExecutor(a.jobs) as ex:
    rows = list(ex.map(one, rec))
(T.RES / "flowr.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
print(len(rows), "scripts;", sum("why" in r for r in rows), "without an answer")
