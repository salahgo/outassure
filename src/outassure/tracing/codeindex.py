"""AST-level code-unit index.

A *code unit* is the smallest piece of Python source whose change we track:

* ``<module>`` skeleton  - all top-level statements, with function and class
  bodies replaced by stubs (name, decorators, signature, bases).  Executed on
  import, so every task importing the module depends on it.
* class skeleton         - class header, class-level statements and *stubs of
  every method* (so adding/removing/overriding a method changes the class).
* function/method body   - the full normalised AST of the definition
  (docstrings removed; nested functions included).

Units are identified as ``<relpath>::<qualname>`` which matches
``code.co_qualname`` of the code object CPython creates for that unit, so the
dynamic tracer (``tracer.py``) can map executed code objects to units without
line-number heuristics.

Normalisation removes docstrings, comments and formatting (the AST does not
contain them).  Renaming a local variable *does* change the digest: we do not
attempt alpha-equivalence, which keeps the analysis conservative.

Fresh-name refinement (documented assumption A3 in the formal model): an
undecorated top-level function whose name is bound exactly once in the module,
is not a dunder and does not shadow a builtin is excluded from the module
skeleton.  Adding such a function therefore does not invalidate every
importer; this is sound unless code enumerates module namespaces reflectively.
"""
from __future__ import annotations

import ast
import builtins
import hashlib
import os
from dataclasses import dataclass, field
from pathlib import Path

_BUILTIN_NAMES = set(dir(builtins))
_SKIP_DIRS = {".git", "__pycache__", ".venv", "venv", "build", "dist", ".outassure", "node_modules"}


@dataclass(frozen=True)
class CodeUnit:
    uid: str
    kind: str  # module | class | function
    digest: str
    path: str
    lineno: int
    end_lineno: int


@dataclass
class CodeIndex:
    root: str
    units: dict[str, CodeUnit] = field(default_factory=dict)
    file_digests: dict[str, str] = field(default_factory=dict)  # relpath -> sha256 of bytes
    parse_errors: dict[str, str] = field(default_factory=dict)
    # reflective features found in this root (tier -> {relpath: [evidence]}) and the normalisation actually used
    reflective: dict[str, dict[str, list[str]]] = field(default_factory=dict)
    mode: dict[str, bool] = field(default_factory=dict)

    def digest(self, uid: str) -> str | None:
        u = self.units.get(uid)
        return u.digest if u else None


# --------------------------------------------------------------------------------------------------------------
# Normalisation soundness (workplan T2).  Normalisation discards docstrings, comments/formatting/line positions and,
# with the fresh-name refinement, fresh top-level functions.  Python code can observe each of these:
#   doc        __doc__, inspect.getdoc, CLI libraries that build help/parsers from docstrings
#   source     inspect.getsource & co., frame/line-number introspection, TorchScript (compiles from source)
#   namespace  globals()/vars()/dir()/locals(), __subclasses__, getmembers, sys.modules, entry points
# If any module of a root uses a feature of a tier, the corresponding normalisation is disabled for the whole root
# (the observed object may live in another module).  This turns assumption A3 into a checked condition.
_REFLECT_ATTR = {
    "doc": {"__doc__", "getdoc"},
    # getsourcefile/getfile reveal only the file *path*, which normalisation does not discard
    "source": {"getsource", "getsourcelines", "findsource", "getcomments", "co_firstlineno",
               "f_lineno", "_getframe", "currentframe", "getframeinfo", "getouterframes", "co_lines", "script"},
    "namespace": {"__subclasses__", "getmembers", "__dict__", "entry_points", "iter_entry_points", "modules"},
}
# locals() (and argument-less vars()/dir() inside a function) see function-local names only, never module-level
# definitions, so they cannot observe the fresh-name refinement; globals(), dir(x) and vars(x) can.
_REFLECT_CALL = {"namespace": {"globals", "vars", "dir"}, "doc": set(), "source": set()}
_REFLECT_IMPORT = {"doc": {"docopt", "click", "typer", "fire", "argh", "plac", "docstring_parser"},
                   "source": {"linecache", "traceback"}, "namespace": {"pkg_resources"}}


def reflective_features(tree: ast.AST) -> dict[str, list[str]]:
    """Constructs in ``tree`` that can observe information removed by normalisation (tier -> evidence)."""
    found: dict[str, list[str]] = {}

    def add(tier, ev):
        found.setdefault(tier, []).append(ev)

    for n in ast.walk(tree):
        if isinstance(n, ast.Attribute):
            for tier, names in _REFLECT_ATTR.items():
                if n.attr in names:
                    if n.attr == "modules" and not (isinstance(n.value, ast.Name) and n.value.id == "sys"):
                        continue
                    if n.attr == "script" and not (isinstance(n.value, ast.Attribute) and n.value.attr == "jit"):
                        continue
                    if n.attr == "__dict__" and not (isinstance(n.value, ast.Name)):
                        continue
                    add(tier, f"{n.attr}@{n.lineno}")
        elif isinstance(n, ast.Name) and n.id == "__doc__":
            add("doc", f"__doc__@{n.lineno}")
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            for tier, names in _REFLECT_CALL.items():
                if n.func.id in names:
                    add(tier, f"{n.func.id}()@{n.lineno}")
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            mods = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""]
            names = [a.name for a in n.names]
            for tier, libs in _REFLECT_IMPORT.items():
                for m in mods:
                    if m.split(".")[0] in libs:
                        add(tier, f"import {m}@{n.lineno}")
            if isinstance(n, ast.ImportFrom) and (n.module or "").split(".")[0] == "inspect":
                for nm in names:
                    for tier, attrs in _REFLECT_ATTR.items():
                        if nm in attrs:
                            add(tier, f"from inspect import {nm}@{n.lineno}")
    return found


    def to_json(self) -> dict:
        return {
            "root": self.root,
            "units": {k: [u.kind, u.digest, u.path, u.lineno, u.end_lineno] for k, u in self.units.items()},
            "files": self.file_digests,
            "parse_errors": self.parse_errors,
        }

    @classmethod
    def from_json(cls, d: dict) -> "CodeIndex":
        idx = cls(root=d["root"])
        for k, (kind, dig, path, lo, hi) in d["units"].items():
            idx.units[k] = CodeUnit(k, kind, dig, path, lo, hi)
        idx.file_digests = d["files"]
        idx.parse_errors = d.get("parse_errors", {})
        return idx


def _h(s: str | bytes) -> str:
    if isinstance(s, str):
        s = s.encode()
    return hashlib.sha256(s).hexdigest()[:20]


def _strip_doc(body: list[ast.stmt]) -> list[ast.stmt]:
    if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) \
            and isinstance(body[0].value.value, str):
        body = body[1:]
    return body or [ast.Pass()]


class _DocStripper(ast.NodeTransformer):
    def _visit_body_owner(self, node):
        self.generic_visit(node)
        node.body = _strip_doc(node.body)
        return node

    visit_FunctionDef = _visit_body_owner
    visit_AsyncFunctionDef = _visit_body_owner
    visit_ClassDef = _visit_body_owner

    def visit_Module(self, node):
        self.generic_visit(node)
        if node.body and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant) \
                and isinstance(node.body[0].value.value, str):
            node.body = node.body[1:]
        return node


def _dump(node: ast.AST) -> str:
    return ast.dump(node, annotate_fields=True, include_attributes=False)


def _docstring_stmt(body) -> list[ast.stmt]:
    if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) \
            and isinstance(body[0].value.value, str):
        return [body[0]]
    return []


def _stub_function(fn: ast.FunctionDef | ast.AsyncFunctionDef, keep_doc: bool = False) -> ast.AST:
    # Name, decorators, arguments (incl. defaults) and return annotation are
    # evaluated when the ``def`` statement executes; the body is not.  When docstrings are observable (doc tier),
    # the docstring (stored in fn.__doc__ at def time) is part of the stub, hence of the enclosing skeleton.
    body = (_docstring_stmt(fn.body) if keep_doc else []) + [ast.Pass()]
    stub = type(fn)(name=fn.name, args=fn.args, body=body, decorator_list=fn.decorator_list,
                    returns=fn.returns, type_comment=None, type_params=getattr(fn, "type_params", []))
    return stub


def _class_skeleton(cls: ast.ClassDef, keep_doc: bool = False) -> ast.ClassDef:
    body = []
    for st in cls.body:
        if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef)):
            body.append(_stub_function(st, keep_doc))
        elif isinstance(st, ast.ClassDef):
            body.append(ast.ClassDef(name=st.name, bases=st.bases, keywords=st.keywords, body=[ast.Pass()],
                                     decorator_list=st.decorator_list, type_params=getattr(st, "type_params", [])))
        else:
            body.append(st)
    return ast.ClassDef(name=cls.name, bases=cls.bases, keywords=cls.keywords, body=body or [ast.Pass()],
                        decorator_list=cls.decorator_list, type_params=getattr(cls, "type_params", []))


def _bound_names(tree: ast.Module) -> dict[str, int]:
    counts: dict[str, int] = {}
    for st in tree.body:
        names: list[str] = []
        if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names = [st.name]
        elif isinstance(st, (ast.Import, ast.ImportFrom)):
            names = [(a.asname or a.name).split(".")[0] for a in st.names]
        else:
            for n in ast.walk(st):
                if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                    names.append(n.id)
        for n in names:
            counts[n] = counts.get(n, 0) + 1
    return counts


def is_main_guard(st: ast.stmt) -> bool:
    """``if __name__ == "__main__":`` without an else-branch (its body never runs on import)."""
    if not isinstance(st, ast.If) or st.orelse:
        return False
    t = st.test
    return (isinstance(t, ast.Compare) and len(t.ops) == 1 and isinstance(t.ops[0], ast.Eq)
            and isinstance(t.left, ast.Name) and t.left.id == "__name__"
            and isinstance(t.comparators[0], ast.Constant) and t.comparators[0].value == "__main__")


def _module_skeleton(tree: ast.Module, fresh_name_refinement: bool = True, keep_doc: bool = False) -> ast.Module:
    bound = _bound_names(tree)
    body = []
    for st in tree.body:
        if is_main_guard(st):
            continue  # separate <main> unit; a dependency only if its body lines execute
        if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef)):
            fresh = (fresh_name_refinement and not st.decorator_list and bound.get(st.name, 0) == 1
                     and not (st.name.startswith("__") and st.name.endswith("__"))
                     and st.name not in _BUILTIN_NAMES
                     and not (keep_doc and _docstring_stmt(st.body)))  # an observable docstring is not "fresh"
            if fresh:
                continue  # assumption A3: a fresh, undecorated name cannot alter executed code
            body.append(_stub_function(st, keep_doc))
        elif isinstance(st, ast.ClassDef):
            body.append(_class_skeleton(st, keep_doc) if keep_doc else
                        ast.ClassDef(name=st.name, bases=st.bases, keywords=st.keywords, body=[ast.Pass()],
                                     decorator_list=st.decorator_list, type_params=getattr(st, "type_params", [])))
        else:
            body.append(st)
    return ast.Module(body=body, type_ignores=[])


def _walk_defs(body, prefix: str, relpath: str, out: dict[str, CodeUnit], keep_doc: bool = False):
    for st in body:
        if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef)):
            q = f"{prefix}{st.name}"
            out[f"{relpath}::{q}"] = CodeUnit(f"{relpath}::{q}", "function", _h(_dump(st)), relpath,
                                              st.lineno, st.end_lineno or st.lineno)
            _walk_defs(st.body, f"{q}.<locals>.", relpath, out, keep_doc)
        elif isinstance(st, ast.ClassDef):
            q = f"{prefix}{st.name}"
            out[f"{relpath}::{q}"] = CodeUnit(f"{relpath}::{q}", "class", _h(_dump(_class_skeleton(st, keep_doc))),
                                              relpath, st.lineno, st.end_lineno or st.lineno)
            _walk_defs(st.body, f"{q}.", relpath, out, keep_doc)
        else:
            # defs nested in if/try/with/for blocks at the same scope level
            for fld in ("body", "orelse", "finalbody", "handlers"):
                sub = getattr(st, fld, None)
                if isinstance(sub, list) and sub and isinstance(sub[0], (ast.stmt, ast.excepthandler)):
                    inner = []
                    for s in sub:
                        inner.extend(s.body if isinstance(s, ast.excepthandler) else [s])
                    _walk_defs(inner, prefix, relpath, out, keep_doc)


def index_source(src: str, relpath: str, fresh_name_refinement: bool = True, keep_doc: bool = False,
                 raw_source: bool = False) -> dict[str, CodeUnit]:
    tree = ast.parse(src)
    if not keep_doc:
        tree = _DocStripper().visit(tree)
    out: dict[str, CodeUnit] = {}
    skel = _module_skeleton(tree, fresh_name_refinement, keep_doc)
    n_lines = src.count("\n") + 1
    out[f"{relpath}::<module>"] = CodeUnit(f"{relpath}::<module>", "module", _h(_dump(skel)), relpath, 1, n_lines)
    mains = [st for st in tree.body if is_main_guard(st)]
    if mains:
        body_lo = min(st.body[0].lineno for st in mains)
        hi = max(st.end_lineno or st.lineno for st in mains)
        out[f"{relpath}::<main>"] = CodeUnit(f"{relpath}::<main>", "main", _h("".join(_dump(m) for m in mains)),
                                             relpath, body_lo, hi)
    _walk_defs([st for st in tree.body if not is_main_guard(st)], "", relpath, out, keep_doc)
    if raw_source:
        # source text / line positions are observable: every unit depends on the exact bytes of its file
        fd = _h(src)
        out = {k: CodeUnit(u.uid, u.kind, _h(fd + u.uid), u.path, u.lineno, u.end_lineno) for k, u in out.items()}
    return out


def iter_project_files(root: str | Path, include_ext=(".py",), extra_ext=(".pyx", ".pxd", ".c", ".cpp", ".h")):
    root = Path(root)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in _SKIP_DIRS and not d.startswith(".")]
        for fn in filenames:
            if fn.endswith(include_ext) or fn.endswith(extra_ext):
                yield Path(dirpath) / fn


def scan_reflective(root: str | Path) -> dict[str, dict[str, list[str]]]:
    """Reflective features of every Python file under ``root`` (tier -> {relpath: evidence})."""
    root = Path(root).resolve()
    out: dict[str, dict[str, list[str]]] = {}
    for p in iter_project_files(root, extra_ext=()):
        try:
            tree = ast.parse(p.read_bytes().decode("utf-8", "replace"))
        except SyntaxError:
            continue
        for tier, ev in reflective_features(tree).items():
            out.setdefault(tier, {})[str(p.relative_to(root))] = ev
    return out


def build_index(root: str | Path, fresh_name_refinement: bool = True, reflective_checks: bool | None = None,
                tiers: set[str] | None = None) -> CodeIndex:
    """``tiers``: reflective tiers detected anywhere in the research state (all roots, incl. the harness); an object
    in this root may be observed from another root, so the state-level union decides the normalisation."""
    """Index every Python (and compiled-extension source) file under ``root``."""
    root = Path(root).resolve()
    idx = CodeIndex(root=str(root))
    files = list(iter_project_files(root))
    trees: dict[str, ast.AST] = {}
    for p in files:
        if p.suffix == ".py":
            try:
                trees[str(p)] = ast.parse(p.read_bytes().decode("utf-8", "replace"))
            except SyntaxError:
                continue
            for tier, ev in reflective_features(trees[str(p)]).items():
                idx.reflective.setdefault(tier, {})[str(p.relative_to(root))] = ev
    if reflective_checks is None:  # ablation switch for experiments (R4): OUTASSURE_REFLECTIVE_CHECKS=0
        reflective_checks = os.environ.get("OUTASSURE_REFLECTIVE_CHECKS", "1") != "0"
    if not reflective_checks:
        idx.reflective = {}
    active = set(idx.reflective) | (set(tiers) if (tiers and reflective_checks) else set())
    keep_doc = "doc" in active
    raw_source = "source" in active
    fresh = fresh_name_refinement and "namespace" not in active
    idx.mode = {"keep_doc": keep_doc, "raw_source": raw_source, "fresh_name_refinement": fresh}
    for p in files:
        rel = str(p.relative_to(root))
        data = p.read_bytes()
        idx.file_digests[rel] = _h(data)
        if p.suffix != ".py":
            # Compiled-extension sources (Cython/C) are tracked at file level only.
            idx.units[f"{rel}::<file>"] = CodeUnit(f"{rel}::<file>", "file", _h(data), rel, 1, 1)
            continue
        try:
            idx.units.update(index_source(data.decode("utf-8", "replace"), rel, fresh, keep_doc, raw_source))
        except SyntaxError as exc:  # keep going; treat the whole file as one opaque unit
            idx.parse_errors[rel] = str(exc)
            idx.units[f"{rel}::<file>"] = CodeUnit(f"{rel}::<file>", "file", _h(data), rel, 1, 1)
    return idx


def resolve_qualname(idx: CodeIndex, relpath: str, qualname: str) -> str | None:
    """Map a code object's (file, co_qualname) to the most specific indexed unit.

    Lambdas, genexprs and other anonymous code objects map to their enclosing
    named unit; module-level code maps to ``<module>``.
    """
    q = qualname
    while True:
        uid = f"{relpath}::{q}"
        if uid in idx.units:
            return uid
        if "." not in q:
            break
        q = q.rsplit(".", 1)[0]
        if q.endswith(".<locals>"):
            q = q[: -len(".<locals>")]
    uid = f"{relpath}::<module>"
    if uid in idx.units:
        return uid
    uid = f"{relpath}::<file>"
    return uid if uid in idx.units else None
