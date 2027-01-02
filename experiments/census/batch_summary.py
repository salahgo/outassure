"""Adding all absent packages at once against the first-open policy (D173, M3), from the records of batch.py.  -> results/stable/batch.json"""
import json
import statistics

from stable_summary import R as S

read = lambda f: list(map(json.loads, open(f)))  # noqa: E731
b = {}
for c in ("cran", "articles"):
    R = read(S / f"batch_{c}.jsonl")
    med = lambda f: statistics.median(r[f] for r in R)  # noqa: E731
    ok = [r for r in R if r["status"] == ["ok", "ok"]]
    b[c] = {"scripts": len(R), "packages": [med("first"), med("batch")], "more": sum(r["batch"] > r["first"] for r in R), "equal": sum(r["batch"] == r["first"] for r in R), "fewer": sum(r["batch"] < r["first"] for r in R), "contains": sum(r["contains"] for r in R),
            "runs": [med("runs_first"), med("runs_batch")], "runs total": [sum(r["runs_first"] for r in R), sum(r["runs_batch"] for r in R)], "most runs": [max(r["runs_first"] for r in R), max(r["runs_batch"] for r in R)],
            "extra, median of those with more": statistics.median([r["batch"] - r["first"] for r in R if r["batch"] > r["first"]] or [0]), "extra, most": max(r["batch"] - r["first"] for r in R),
            "fail": [sum(r["status"][0] != "ok" for r in R), sum(r["status"][1] != "ok" for r in R)], "fail only first": sum(r["status"][0] != "ok" and r["status"][1] == "ok" for r in R), "fail only batch": sum(r["status"][0] == "ok" and r["status"][1] != "ok" for r in R),
            "both end": len(ok), "same output": sum(r["same_output"] is True for r in ok), "other output": sum(r["same_output"] is False for r in ok), "not comparable": sum(r["same_output"] is None for r in ok)}
(S / "batch.json").write_text(json.dumps(b, indent=0))
print(json.dumps(b))
