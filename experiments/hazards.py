"""How common is code that reacts to absent files? Static count over the original code of the used artifacts (post hoc, descriptive)."""
import ast
import json

from kit import CASES, RES, Case

KIND = {"listing": {"listdir", "scandir", "glob", "iglob", "rglob", "iterdir", "walk"},
        "existence test": {"exists", "isfile", "isdir", "is_file", "is_dir"}}


def scan(src):
    out = set()
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError):
        return None
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            f = n.func
            name = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else ""
            for k, v in KIND.items():
                if name in v:
                    out.add(k)
        if isinstance(n, ast.Try):
            caught = {x.id for h in n.handlers for x in ast.walk(h.type) if isinstance(x, ast.Name)} if all(
                h.type for h in n.handlers) else {"*"}
            body = [x for b in n.body for x in ast.walk(b)]
            if any(isinstance(x, (ast.Import, ast.ImportFrom)) for x in body) and caught & {
                    "*", "ImportError", "ModuleNotFoundError", "Exception"}:
                out.add("import fallback")
            if any(isinstance(x, ast.Call) and getattr(x.func, "id", getattr(x.func, "attr", "")) in ("open", "load") for x in body) \
                    and caught & {"*", "OSError", "IOError", "FileNotFoundError", "Exception"}:
                out.add("swallowed open")
    return out


res = {}
for c in CASES:
    base = Case(c).state("ref").base / "upstream"
    found, files, bad = {}, 0, 0
    for p in list(base.rglob("*.py")) + list(base.rglob("*.ipynb")):
        t = p.read_text(errors="replace")
        if p.suffix == ".ipynb":
            try:
                t = "\n".join("\n".join(l for l in "".join(x["source"]).splitlines() if not l.lstrip().startswith(("%", "!")))
                              for x in json.loads(t)["cells"] if x["cell_type"] == "code")
            except (ValueError, KeyError):
                bad += 1
                continue
        s = scan(t)
        files += 1
        if s is None:
            bad += 1
            continue
        for k in s:
            found[k] = found.get(k, 0) + 1
    res[c] = {"files": files, "unparsed": bad, "found": found}
    print(c, res[c])
(RES / "hazards.json").write_text(json.dumps(res, indent=1))
