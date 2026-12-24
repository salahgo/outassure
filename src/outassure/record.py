"""File accesses of a process tree, parsed from ``strace -f -y -e trace=%file,connect``.

Every access goes through the kernel, so reads by native libraries, the dynamic loader and child processes are seen.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

STRACE = ["strace", "-f", "--seccomp-bpf", "-y", "-qq", "-s", "4096", "-e", "signal=none",
          "-e", "trace=%file,connect,fchdir"]
STRACE_OUT = [*STRACE[:-1], "trace=%file,connect,fchdir,write,writev"]  # also orders standard output against refusals
# Refusals on these paths cannot concern a package: the base image is read-only and does not refer to it (D140 A5).
# A project must therefore not be mounted below them.
BASE_IMAGE = ("/usr/", "/etc/", "/bin/", "/sbin/", "/lib/", "/lib32/", "/lib64/", "/libx32/", "/var/", "/opt/", "/sys/", "/dev/")


def concerns_package(path: str) -> bool:
    return not path.startswith(BASE_IMAGE) or path.startswith("/dev/fd/")


_LINE = re.compile(r"^(\d+)\s+(.*)$")
_CALL = re.compile(r"^(\w+)\((.*)$", re.S)
_STR = re.compile(r'"((?:[^"\\]|\\.)*)"')
_AT = re.compile(r"^(?:AT_FDCWD|-?\d+)<((?:[^>\\]|\\.)*)>")
_RET = re.compile(r"\)\s*=\s*(-?\d+|\?)(?:<((?:[^>\\]|\\.)*)>)?(?:\s+(E[A-Z]+))?")
OPENS = {"open", "openat", "openat2", "creat"}
EXECS = {"execve", "execveat"}
STATS = {"stat", "lstat", "newfstatat", "statx", "access", "faccessat", "faccessat2", "readlink", "readlinkat",
         "statfs", "getxattr", "lgetxattr"}


@dataclass
class Trace:
    reads: set[str] = field(default_factory=set)      # regular files whose content was opened for reading or executed
    dirs: set[str] = field(default_factory=set)       # directories opened (listings)
    stats: set[str] = field(default_factory=set)      # successful metadata probes
    writes: set[str] = field(default_factory=set)
    denied: set[str] = field(default_factory=set)     # accesses refused with EACCES/EPERM
    absent: set[str] = field(default_factory=set)     # probes of names that do not exist
    network: set[str] = field(default_factory=set)
    refusals: list[str] = field(default_factory=list)  # refused paths in order of first occurrence
    links: dict[str, str] = field(default_factory=dict)  # symbolic links the program created: name -> target
    certified: int = 0  # bytes of standard output written before the first refusal that concerns the package
    unresolved: int = 0                               # relative path without a known working directory

    def to_json(self) -> dict:
        return {k: (sorted(v) if isinstance(v, set) else v) for k, v in self.__dict__.items()}

    def original(self, path: str) -> str:
        """``path`` with the program's own symbolic links replaced by their targets."""
        for _ in range(40):
            p = path
            while p not in self.links and p != "/":
                p = os.path.dirname(p)
            if p == "/":
                break
            path = os.path.normpath(self.links[p] + path[len(p):])
        return path

    @classmethod
    def from_json(cls, d: dict) -> "Trace":
        return cls(**{k: (set(v) if isinstance(v, list) and k != "refusals" else v) for k, v in d.items()})


def _unescape(s: str) -> str:
    if "\\" not in s:
        return s
    return s.encode("latin-1", "backslashreplace").decode("unicode_escape").encode("latin-1").decode("utf-8", "replace")


def parse(lines, cwd: str) -> Trace:
    """Parse strace output; ``cwd`` is the initial working directory of the traced process."""
    tr = Trace()
    pending: dict[str, str] = {}
    cwds: dict[str, str] = {}
    last_cwd = cwd
    began: dict[str, int] = {}          # line at which a call that was interrupted began
    root, out_pipe, writes, first_refusal = None, None, [], None
    for idx, raw in enumerate(lines):
        m = _LINE.match(raw.rstrip("\n"))
        if not m:
            continue
        pid, rest = m.groups()
        root = root or pid
        if rest.endswith("<unfinished ...>"):
            pending[pid] = rest[: -len("<unfinished ...>")].rstrip()
            began[pid] = idx
            continue
        if rest.startswith("<... "):
            head = pending.pop(pid, None)
            if head is None:
                continue
            rest = head + rest.split(" resumed>", 1)[-1]
            start = began.pop(pid, idx)
        else:
            start = idx
        c = _CALL.match(rest)
        if not c:
            continue
        name, args = c.groups()
        rets = list(_RET.finditer(args))
        if not rets:
            continue
        ret, retpath, err = rets[-1].groups()
        body = args[: rets[-1].start()]
        if name in ("write", "writev"):
            w = re.match(r"(\d+)<((?:pipe|/)[^>]*)>", body)
            if w and out_pipe is None and w[1] == "1" and pid == root:
                out_pipe = w[2]  # standard output of the traced process itself, not of a pipeline it starts
            if w and ret.isdigit():
                writes.append((w[2], idx, int(ret)))
            continue
        if name == "connect":
            if "sa_family=AF_INET" in body:
                tr.network.add(re.sub(r"^\d+<[^>]*>,\s*", "", body)[:160])
            continue
        if name == "fchdir":
            at = _AT.match(body)
            if ret == "0" and at:
                cwds[pid] = last_cwd = _unescape(at.group(1))
            continue
        s = _STR.search(body)
        if not s:
            continue
        if name in ("symlink", "symlinkat") and ret == "0":
            t = [_unescape(x) for x in _STR.findall(body)]
            if len(t) == 2:
                d = re.search(r'AT_FDCWD<([^>]*)>|(?:^|, )\d+<([^>]*)>', body)
                at = _unescape((d[1] or d[2]) if d else cwds.get(pid, last_cwd))
                ln = os.path.normpath(os.path.join(at, t[1]))
                tr.links[ln] = os.path.normpath(os.path.join(os.path.dirname(ln), t[0]))
            continue
        path = _unescape(s.group(1))
        at = _AT.match(body)
        if at:
            last_cwd = _unescape(at.group(1)) if body.startswith("AT_FDCWD") else last_cwd
        if not path.startswith("/"):
            if at:
                base = _unescape(at.group(1))
            else:
                base = cwds.get(pid, last_cwd)
                if pid not in cwds and err in ("EACCES", "EPERM"):
                    tr.unresolved += 1
            path = os.path.join(base, path) if path else base
        path = os.path.normpath(path)
        if err in ("EACCES", "EPERM"):
            if path not in tr.denied:
                tr.refusals.append(path)
            if concerns_package(path):
                first_refusal = start if first_refusal is None else min(first_refusal, start)
            tr.denied.add(path)
            continue
        if err in ("ENOENT", "ENOTDIR"):
            tr.absent.add(path)
            continue
        if err or ret == "?":
            continue
        if name == "chdir":
            cwds[pid] = last_cwd = path
        elif name in OPENS:
            # flags follow the path string (openat2: inside the how struct)
            flags = body[s.end():]
            real = os.path.normpath(_unescape(retpath)) if retpath else path
            wr = "O_WRONLY" in flags or name == "creat"
            rw = "O_RDWR" in flags
            if "O_PATH" in flags:
                tr.stats.add(path)
            elif "O_DIRECTORY" in flags:
                tr.dirs.add(real)
            else:
                if wr or rw or "O_CREAT" in flags:
                    if real not in tr.reads:
                        tr.writes.add(real)
                if not wr and "O_TRUNC" not in flags and real not in tr.writes:
                    tr.reads.add(real)
                if path != real:
                    tr.stats.add(path)
        elif name in EXECS:
            tr.reads.add(path)
        elif name in STATS:
            tr.stats.add(path)
        else:
            tr.stats.add(path)
    # a write counts if it had finished before the first refused call began
    tr.certified = sum(n for f, end, n in writes if f == out_pipe and (first_refusal is None or end < first_refusal))
    if tr.unresolved:
        tr.certified = 0
    return tr
