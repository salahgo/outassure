"""Certified islands: which steps of a script still print what the complete project would print, although an earlier step was refused a file.

The steps of the run in the package are described by runner.R; refusals are located between its markers in the system-call trace.  A step is *exposed* if it was refused a file
or mentions something an exposed step may have changed.  What an exposed step may change (its frame) is: variables any of its branches assigns, objects with reference semantics
it mentions, the random number state, the state of the graphics device, files of the working directory and of the temporary directory, and what attaching or loading an absent package makes visible (its exports, data and the classes it
registers methods for; all of this is shipped metadata).  Steps that are not exposed are certified (Theorem `islands`).  Assumption beyond the monitor's: absent packages have no
other effect on code that does not name them.
"""
from __future__ import annotations

import posixpath
import re
from dataclasses import dataclass, field

from .record import concerns_package

EVERYTHING = "*"
FILES, GRAPHICS, RNG = "<files>", "<graphics>", ".Random.seed"
_PKG = re.compile(r"/tk/(?:lib|sh)/([^/]+)/(.*)")
_MARK = re.compile(r'"/tk/mark/(\d+)"')


@dataclass
class StepInfo:
    index: int
    names: set = field(default_factory=set)
    assigned: set = field(default_factory=set)
    byref: set = field(default_factory=set)
    classes: set = field(default_factory=set)
    clean: set = field(default_factory=set)
    wide: set = field(default_factory=set)
    out: list = field(default_factory=list)
    rng: bool = False
    reflective: bool = False
    error: str | None = None
    refused: bool = False
    attempted: set = field(default_factory=set)  # packages whose loading began (their namespace metadata were read) or was refused
    reads_files: bool = False


def read_steps(text: str) -> list[StepInfo]:
    steps, cur = [], None
    for line in text.split("\n"):
        k, _, v = line.partition("\t")
        if k == "step":
            cur = StepInfo(int(v))
        elif cur is None:
            continue
        elif k == "end":
            steps.append(cur)
            cur = None
        elif k == "out":
            cur.out.append(v)
        elif k in ("rng", "reflective"):
            setattr(cur, k, True)
        elif k == "error":
            cur.error = v
        elif k in ("names", "assigned", "byref", "classes", "clean", "wide"):
            getattr(cur, k).add(v)
    return steps


def locate(lines, steps: list[StepInfo], cwd: str) -> bool:
    """Mark the steps in which a read concerning the package was refused, or that looked at files a script can write: those of the working directory and of /tmp.
    Any access inside a step counts except opening a file only to write it, asking whether these two directories or the session's temporary directory exist, the first look at a
    fresh random name (``tempfile``), the default plot file, and the search of ``data()`` for a folder "data".
    Returns True if something was refused before the first step (then nothing is certified)."""
    by = {s.index: s for s in steps}
    now, early, inside = None, False, False
    seen: set[str] = set()
    open_calls: dict[str, int | None] = {}
    for raw in lines:
        m = _MARK.search(raw)
        if m:
            now, inside = int(m[1]) or now, m[1] != "0"  # marker 0 closes a step; refusals between steps are charged to the step before
            continue
        pid = raw.split(" ", 1)[0]
        if raw.rstrip().endswith("<unfinished ...>"):
            open_calls[pid] = now
            open_calls[pid + "s"] = raw  # type: ignore[assignment]
            continue
        at, text = now, raw
        if "<... " in raw:
            at, text = open_calls.pop(pid, now), str(open_calls.pop(pid + "s", "")) + raw
        q = re.search(r'"((?:[^"\\]|\\.)*)"', text)
        if not q:
            continue
        p = q[1]
        if not p.startswith("/"):
            d = re.search(r"<([^>]*)>", text)
            p = posixpath.normpath((d[1] if d else cwd) + "/" + p)
        lib = _PKG.match(p)
        if lib and at in by and (lib[2] == "Meta/nsInfo.rds" or "= -1 EACCES" in text):
            by[at].attempted.add(lib[1])
        if "= -1 EACCES" in text or "= -1 EPERM" in text:
            if concerns_package(p):
                if at is None:
                    early = True
                elif at in by:
                    by[at].refused = True
        elif at in by and inside and p.startswith((cwd, "/tmp/")) and not ("O_WRONLY" in text and "open" in text):
            fresh, _ = p not in seen, seen.add(p)
            home = p == cwd or re.fullmatch(r"/tmp/Rtmp\w+", p)
            if (home and "open" not in text.split("(")[0]) or p == cwd + "/Rplots.pdf" or (p == cwd + "/data" and "ENOENT" in text) \
                    or (fresh and "ENOENT" in text and re.fullmatch(r"/tmp/Rtmp\w+/[^/]*[0-9a-f]{8,}[^/]*", p)):
                continue
            by[at].reads_files = True
    return early


ATTACH = {"library", "require"}


def certify(steps: list[StepInfo], absent: set[str], meta: dict[str, dict], generics: set[str], graphics: set[str] = frozenset(), early: bool = False,
            relevant: set[str] | None = None, off: frozenset = frozenset(), strict: bool = False) -> list[bool]:
    """Certified steps.  ``absent``: packages whose content is missing.  ``meta[p]``: shipped metadata of every package: exports (None if given by a pattern), methods
    ((generic, class) pairs), attaches (packages attached with it) and needs (packages loaded with it).  ``generics``: S3 generics of base R, which any code may call.  ``graphics``: functions that use the graphics device.
    ``relevant``: packages of this installation, if ``meta`` describes more.  ``off`` removes parts of the frame (for the ablation only): state, files, exports, methods, callers.
    ``strict``: an absent method for a base generic exposes every later step that prints, whatever classes were observed."""
    taint: set[str] = {EVERYTHING} if early else set()
    owner: dict[str, set[str]] = {}   # generic -> shipped packages that export it
    for p, x in meta.items():
        if p not in absent:
            for g in x["exports"] or ():
                owner.setdefault(g, set()).add(p)

    def closure(p):
        seen, todo = set(), [p]
        while todo:
            q = todo.pop()
            if q in meta and q not in seen:
                seen.add(q)
                todo += meta[q]["needs"]
        return seen
    shipped = {p: closure(p) for p in meta if p not in absent and (relevant is None or p in relevant)}

    def callers(methods):
        """What shipped packages export that may call a generic for which an absent package would have registered methods (D143 A2)."""
        own = {q for g, _ in methods for q in owner.get(g, ())}
        out = set()
        for p, c in shipped.items():
            if c & own:
                out |= {EVERYTHING} if meta[p]["exports"] is None else meta[p]["exports"]
        return out
    tcls: set[tuple[str, str]] = set()  # methods that absent packages would have registered
    ok = []
    for s in steps:
        if strict and s.out and any(g in generics for g, _ in tcls):
            exposed = True
        else:
            exposed = s.refused or EVERYTHING in taint or bool(s.names & taint) or any(c in s.classes and (g in generics or g in s.names) for g, c in tcls) or (s.rng and RNG in taint and RNG not in s.clean) \
            or (GRAPHICS in taint and bool(s.names & graphics)) or (s.reads_files and FILES in taint) or (s.reflective and bool(taint))
        ok.append(not exposed)
        if not exposed:
            taint -= s.clean
            continue
        taint |= s.assigned | (set() if "state" in off else s.byref | {RNG, GRAPHICS}) | (set() if "files" in off else {FILES})
        if s.wide - {"with", "within", "local", "on.exit", "environment", "exists"}:
            taint.add(EVERYTHING)
        named = {p for p in absent if p in s.names}
        tried = s.attempted & absent
        todo, seen = list(named | tried), set()
        while todo:
            p = todo.pop()
            if p in seen:
                continue
            seen.add(p)
            tcls |= set() if "methods" in off else meta[p]["methods"]
            todo += [q for q in meta[p]["needs"] if q in absent]
        lost = set().union(*(meta[p]["methods"] for p in seen)) if seen else set()
        if s.names & ATTACH and "exports" not in off:
            # a package may attach what it imports when it is attached itself (tidyverse does), which metadata do not say
            for p in {q for p in named for q in meta[p]["attaches"] | meta[p]["needs"] | {p}}:
                x = meta[p]["exports"] if p in meta else set()
                if x is None:
                    taint.add(EVERYTHING)
                else:
                    taint |= x
        if s.refused and not named and not tried:
            # something else was refused; what it would have loaded is unknown
            for p in absent:
                tcls |= set() if "methods" in off else meta[p]["methods"]
                lost |= meta[p]["methods"]
        taint |= set() if "callers" in off else callers(lost)
    return ok
