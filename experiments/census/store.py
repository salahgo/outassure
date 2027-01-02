"""Compact records of the raw work directory, from which all evaluations can be repeated.  -> results/census/raw/{order.txt,cells.jsonl,judged.tsv,judged2.tsv,static.tsv.gz,declared.json,confirm.txt,licences.tsv}

usage: store.py       needs the work directory of the census; everything else in this directory that evaluates needs only these records
"""
import gzip
import json
import re

import analyse as a
import census as C

D = a.RES / "raw"
D.mkdir(exist_ok=True)
(D / "order.txt").write_text("\n".join(C.order()) + "\n")
(D / "confirm.txt").write_text("\n".join(sorted(p["package"] for p in a.packages("confirm"))) + "\n")
A = [d for d in (C.W / "absent/main2", C.W / "absent/main7") if d.exists()] or [C.W / "absent/main"]  # main2, main7: repetitions of the study (D165 A5, A7); a replay has one arm
cells = [{"cell": c.parent.name, **json.loads(c.read_text())} for d in A for c in sorted(d.glob("*/cell.json"))]
(D / "cells.jsonl").write_text("".join(json.dumps(c) + "\n" for c in cells))
for n in ("judged.tsv", "judged2.tsv"):
    (D / n).write_bytes(b"".join((d / n).read_bytes() for d in A))  # notes can hold carriage returns
if (C.W / "static").exists():
    with gzip.GzipFile(D / "static.tsv.gz", "wb", mtime=0) as g:
        for f in sorted((C.W / "static").glob("out*.tsv")):
            g.writelines(x.encode("utf-8", "replace") for x in open(f, errors="replace") if x.startswith(("G\t", "P\t")))
text = lambda p: re.sub(r"\n[ \t]+", " ", (C.W / "lib" / p / "DESCRIPTION").read_text(errors="replace"))  # noqa: E731
field = lambda t, k: (re.search(rf"^{k}:(.*)$", t, re.M) or ["", ""])[1].strip()  # noqa: E731
need = {u["package"] for u in a.units("main")}
(D / "declared.json").write_text(json.dumps({p: sorted({re.sub(r"[\s(].*", "", x.strip()) for k in ("Depends", "Imports", "LinkingTo", "Suggests", "Enhances") for x in field(t, k).split(",")} - {"", "R"}) for p in sorted(need) for t in [text(p)]}))
have = sorted(d.name for d in (C.W / "lib").iterdir() if (d / "DESCRIPTION").exists())
(D / "licences.tsv").write_text("package\tversion\tlicence\n" + "".join(f"{p}\t{field(t, 'Version')}\t{field(t, 'License')}\n" for p in have for t in [text(p)]))  # the records quote short pieces of code and output of these packages
print({f.name: f.stat().st_size for f in sorted(D.iterdir())})
