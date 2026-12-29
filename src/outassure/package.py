"""Partial trees with shadows.

A *shadow* stands for a file that exists in the original but is not shipped: an unreadable sparse file with the
original's name, size and modification time.  Programs that list directories, test existence or compare sizes and times
get the original answer; a content read is refused by the kernel (mode 000) and therefore observable in the trace.
A *bare* tree omits such files, which is what trace-based packagers do.
"""
from __future__ import annotations

import hashlib
import os
import shutil
from pathlib import Path

SKIP = {"__pycache__"}


def scan(root: str | Path, skip_cache: bool = False) -> dict[str, tuple]:
    """relpath -> ("f", size, mtime_ns) | ("l", target) | ("d",)."""
    root = str(root)
    out: dict[str, tuple] = {}
    for d, dirs, files in os.walk(root):
        if skip_cache:
            dirs[:] = [x for x in dirs if x not in SKIP]
        rel = os.path.relpath(d, root)
        rel = "" if rel == "." else rel + "/"
        for x in dirs + files:
            p = os.path.join(d, x)
            st = os.lstat(p)
            if os.path.islink(p):
                out[rel + x] = ("l", os.readlink(p))
            elif os.path.isdir(p):
                out[rel + x] = ("d",)
            else:
                out[rel + x] = ("f", st.st_size, st.st_mtime_ns)
        dirs[:] = [x for x in dirs if not os.path.islink(os.path.join(d, x))]
    return out


def digest(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def make_shadow(dst: str, size: int, mtime_ns: int) -> None:
    fd = os.open(dst, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600)
    try:
        os.truncate(fd, size)
    finally:
        os.close(fd)
    os.utime(dst, ns=(mtime_ns, mtime_ns))
    os.chmod(dst, 0)


def build(src: str | Path, dst: str | Path, keep, mode: str, entries: dict | None = None, link: bool = True,
          dirs_seen: set[str] | None = None, shadow_root: str | None = None) -> dict:
    """Copy ``src`` to ``dst`` keeping the content of ``keep`` (relpaths; None keeps everything).

    mode "shadow": other files become shadows.  mode "bare": they are left out, and so are directories that neither
    contain a kept file nor were accessed (``dirs_seen``).  ``link`` hard-links kept files (read-only use only).
    ``shadow_root``: tree of shadows of the same source, hard-linked instead of re-created.
    """
    src, dst = str(src), str(dst)
    entries = scan(src) if entries is None else entries
    tmp = dst + f".tmp{os.getpid()}"
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    need = None
    if mode == "bare" and keep is not None:
        need = set(dirs_seen or ())
        for k in keep:
            while "/" in k:
                k = k.rsplit("/", 1)[0]
                need.add(k)
    size = {"kept": 0, "kept_bytes": 0, "dropped": 0, "dropped_bytes": 0}
    for rel, e in sorted(entries.items()):
        t = os.path.join(tmp, rel)
        if e[0] == "d":
            if need is None or rel in need:
                os.makedirs(t, exist_ok=True)
        elif e[0] == "l":
            if os.path.isdir(os.path.dirname(t)):
                os.symlink(e[1], t)
        elif keep is None or rel in keep:
            os.makedirs(os.path.dirname(t), exist_ok=True)
            if link:
                os.link(os.path.join(src, rel), t)
            else:
                shutil.copy2(os.path.join(src, rel), t)
            size["kept"] += 1
            size["kept_bytes"] += e[1]
        else:
            size["dropped"] += 1
            size["dropped_bytes"] += e[1]
            if mode == "shadow":
                if shadow_root:
                    os.link(os.path.join(shadow_root, rel), t)
                else:
                    make_shadow(t, e[1], e[2])
    for rel in sorted((r for r, e in entries.items() if e[0] == "d"), key=len, reverse=True) + [""]:  # creating files changed the times of directories
        if os.path.isdir(os.path.join(tmp, rel)) and os.path.isdir(os.path.join(src, rel)):
            s = os.stat(os.path.join(src, rel))
            os.utime(os.path.join(tmp, rel), ns=(s.st_mtime_ns, s.st_mtime_ns))
    if os.path.exists(dst):
        shutil.rmtree(tmp)
    else:
        os.rename(tmp, dst)
    return size


def manifest(src: str | Path, keep, entries: dict | None = None, digests=digest) -> dict:
    """What travels about every file: digest, size, mtime and whether the content is included."""
    entries = scan(src) if entries is None else entries
    return {rel: ({"size": e[1], "mtime_ns": e[2], "sha256": digests(os.path.join(str(src), rel)),
                   "content": keep is None or rel in keep} if e[0] == "f" else
                  {"link": e[1]} if e[0] == "l" else {"dir": True})
            for rel, e in sorted(entries.items())}
