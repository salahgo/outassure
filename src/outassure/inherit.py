"""Which recorded results survive an edit, decided from the recorded accesses and the manifests alone.

A recorded result is inherited iff nothing its run asked for has changed: contents (digest), probed names (kind, and
digest for files), listings (names) and names that were absent.  Modification times and permission bits are not
compared.  Changed or refused inputs of a task propagate to the tasks that read its output.
"""
from __future__ import annotations

import posixpath


def answer(man: dict, rel: str, listing: bool):
    """What the manifest of a tree says about a relative path."""
    if rel in ("", "."):
        e = {"dir": True}
    else:
        e = man.get(rel)
    if e is None:
        # a name below a symbolic link or below nothing: absent unless the link is an outside mount
        return None
    if "dir" in e:
        if not listing:
            return "dir"
        pre = "" if rel in ("", ".") else rel + "/"
        return tuple(sorted(k[len(pre):] for k in man if k.startswith(pre) and "/" not in k[len(pre):]))
    return ("link", e["link"]) if "link" in e else ("file", e["sha256"])


def changed_reads(trace: dict[str, set], old: dict, new: dict) -> list[str]:
    """Recorded queries (relative paths; keys reads, stats, dirs, absent) answered differently by ``new``."""
    out = []
    for kind in ("reads", "stats", "dirs", "absent"):
        for p in trace.get(kind, ()):
            p = posixpath.normpath(p) if p else ""
            if answer(old, p, kind == "dirs") != answer(new, p, kind == "dirs"):
                out.append(p)
    return sorted(set(out))


def decide(order: list[str], needs: dict, traces: dict, old: dict, new: dict, rerun) -> dict[str, tuple]:
    """Status of every task: ("inherited", None), ("rerun", outputs), ("flagged", names) or ("blocked", parent).

    ``rerun(task, inputs)`` executes a task in the edited package and returns (outputs, flags, unchanged), where
    ``unchanged`` says whether the outputs equal the recorded ones (then descendants may still inherit).
    """
    res: dict[str, tuple] = {}
    same: dict[str, bool] = {}
    for t in order:
        bad = [p for p in needs.get(t, ()) if res[p][0] in ("flagged", "blocked")]
        if bad:
            res[t], same[t] = ("blocked", bad[0]), False
        elif t in traces and not changed_reads(traces[t], old, new) and all(same[p] for p in needs.get(t, ())):
            res[t], same[t] = ("inherited", None), True
        else:
            out, flags, unchanged = rerun(t, {p: res[p] for p in needs.get(t, ())})
            res[t] = ("flagged", flags) if flags else ("rerun", out)
            same[t] = bool(unchanged) and not flags
    return res
