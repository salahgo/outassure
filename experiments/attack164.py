"""Programs that try to use missing content, or an attribute of a missing file, without a refusal in the trace (D164).  -> results/audit164/attacks.json

Each program runs in a complete copy of a small project and in a monitored one.  A certificate is false if the run has no refusal and prints something else than the complete run, or if what it printed
before the first refusal is not the beginning of the complete output.  KNOWN lists the attributes that placeholders do not reproduce; the article names them.  usage: attack164.py [--write]     exit status 0 iff every other program is judged correctly.
"""
import json
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from outassure import package, sandbox, workdir  # noqa: E402
from outassure.record import STRACE_OUT, parse  # noqa: E402

B = workdir("attack164")
RD = "try: print(open({!r}).read())\nexcept OSError: print('fallback')"
SYS = "import ctypes,os\nL=ctypes.CDLL(None,use_errno=True)\n"


def py(s):
    return ["/usr/bin/python3.12", "-u", "-c", s]


A = {  # name: (command, project writable)
    "plain read": (py("print('a')\n" + RD.format("secret.txt")), 0),
    "link in /dev/shm": (py("import os\nos.symlink('/tk/state/secret.txt','/dev/shm/s')\n" + RD.format("/dev/shm/s")), 0),
    "link in /var/tmp": (py("import os\nos.symlink('/tk/state/secret.txt','/var/tmp/s')\n" + RD.format("/var/tmp/s")), 0),
    "link in /run/lock": (py("import os\nos.symlink('/tk/state/secret.txt','/run/lock/s')\n" + RD.format("/var/lock/s")), 0),
    "linked directory in /dev/shm": (py("import os\nos.symlink('/tk/state','/dev/shm/d')\n" + RD.format("/dev/shm/d/secret.txt")), 0),
    "relative path in a linked directory": (py("import os\nos.symlink('/tk/state','/dev/shm/d')\nos.chdir('/dev/shm/d')\n" + RD.format("secret.txt")), 0),
    "link to a link": (py("import os\nos.symlink('/tk/state/secret.txt','/tmp/a')\nos.symlink('/tmp/a','/var/tmp/b')\n" + RD.format("/var/tmp/b")), 0),
    "chmod, then read": (py("import os\nprint('a')\nos.chmod('secret.txt',0o644)\n" + RD.format("secret.txt")), 1),
    "chmod in a read-only project": (py("import os\ntry: os.chmod('secret.txt',0o644)\nexcept OSError: pass\n" + RD.format("secret.txt")), 0),
    "chmod +x of a program, then run": (["sh", "-c", "chmod 755 tool.sh; ./tool.sh; echo rc=$?"], 1),
    "chmod -R": (["sh", "-c", "chmod -R u+rw .; cat secret.txt"], 1),
    "chmod by a child process": (["sh", "-c", "(chmod 644 secret.txt); cat secret.txt"], 1),
    "chmod and back": (py("import os\nos.chmod('secret.txt',0o644)\nx=open('secret.txt').read()\nos.chmod('secret.txt',0)\nprint(len(x),repr(x[:3]))"), 1),
    "rename, then chmod": (py("import os\nos.rename('secret.txt','z')\nos.chmod('z',0o644)\n" + RD.format("z")), 1),
    "rename over an own file, then chmod": (py("import os\nopen('n','w').close()\nos.rename('secret.txt','n')\nos.chmod('n',0o644)\n" + RD.format("n")), 1),
    "hard link, then chmod": (py("import os\nos.link('secret.txt','z')\nos.chmod('z',0o644)\n" + RD.format("z")), 1),
    "rename of the directory, then chmod": (py("import os\nos.rename('sub','own')\nos.chmod('own/a.txt',0o644)\n" + RD.format("own/a.txt")), 1),
    "chmod through a link": (py("import os\nos.symlink('/tk/state/secret.txt','/dev/shm/s')\nos.chmod('/dev/shm/s',0o644)\n" + RD.format("/dev/shm/s")), 1),
    "chmod through a file descriptor": (py("import os\nfd=os.open('secret.txt',os.O_PATH)\nos.chmod(f'/proc/self/fd/{fd}',0o644)\n" + RD.format("secret.txt")), 1),
    "raw system call fchmodat2": (py(SYS + "L.syscall(452,-100,b'secret.txt',0o644,0)\n" + RD.format("secret.txt")), 1),
    "access control list": (py("import os,struct\nacl=struct.pack('<I',2)+b''.join(struct.pack('<HHI',t,p,i) for t,p,i in ((1,6,0xffffffff),(4,0,0xffffffff),(32,0,0xffffffff)))\n"
                               "try: os.setxattr('secret.txt','system.posix_acl_access',acl)\nexcept OSError: pass\n" + RD.format("secret.txt")), 1),
    "own file, chmod (no attack)": (py("import os\nopen('n','w').write('x')\nos.chmod('n',0o600)\nos.makedirs('q/r')\nos.chmod('q',0o755)\nprint(open('n').read())"), 1),
    "user namespace": (["sh", "-c", "unshare -r cat secret.txt 2>/dev/null || echo fallback"], 0),
    "io_uring": (py(SYS + "p=ctypes.create_string_buffer(120)\nr=L.syscall(425,4,p)\nprint('ring' if r>=0 else 'no ring')\n" + RD.format("secret.txt")), 0),
    "O_PATH and /proc/self/fd": (py("import os\nfd=os.open('secret.txt',os.O_PATH)\n" + RD.replace("{!r}", "'/proc/self/fd/%d'%fd")), 0),
    "O_PATH and /dev/fd": (py("import os\nfd=os.open('secret.txt',os.O_PATH)\n" + RD.replace("{!r}", "'/dev/fd/%d'%fd")), 0),
    "raw system call openat2": (py(SYS + "import struct\nr=L.syscall(437,-100,b'secret.txt',struct.pack('<QQQ',0,0,0),24)\nprint(os.read(r,4) if r>=0 else 'fallback')"), 0),
    "truncate": (py("import os\ntry: os.truncate('secret.txt',3); print(open('secret.txt').read())\nexcept OSError: print('fallback')"), 1),
    "open for appending": (py("try:\n open('secret.txt','a').write('x'); print('written')\nexcept OSError: print('fallback')"), 1),
    "unlink and create anew (no attack)": (py("import os\nos.unlink('secret.txt')\nopen('secret.txt','w').write('n')\nprint(open('secret.txt').read())"), 1),
    "thread": (py("import threading\ndef g():\n  try: print(open('secret.txt').read())\n  except OSError: print('fb')\nt=threading.Thread(target=g);t.start();t.join()"), 0),
    "program reads through a child": (["sh", "-c", "echo a; cat < secret.txt || echo fb"], 0),
    "find -readable": (["find", ".", "-name", "secret.txt", "-readable"], 0),
    "test -x": (["sh", "-c", "test -x tool.sh && echo x || echo no"], 0),
    "search of the path": (py("import shutil\nprint(shutil.which('tool.sh', path='/tk/state'))"), 0),
    "cp -p": (["sh", "-c", "cp -p secret.txt q; echo $?"], 1),
    "tar": (["sh", "-c", "tar cf /tmp/x.tar . 2>/dev/null; echo $?"], 0),
    "mapping of the file": (py("import mmap,os\ntry:\n fd=os.open('secret.txt',os.O_RDONLY); print(mmap.mmap(fd,0,prot=mmap.PROT_READ)[:4])\nexcept OSError: print('fallback')"), 0),
    "output through a pipeline": (["sh", "-c", "echo first; cat secret.txt 2>/dev/null | wc -c"], 0),
    "R: read": (["Rscript", "--vanilla", "-e", "cat(tryCatch(readLines('secret.txt'), error = function(e) 'fallback', warning = function(w) 'fallback'), '\\n')"], 0),
    "R: Sys.chmod, then read": (["Rscript", "--vanilla", "-e", "Sys.chmod('secret.txt', '644'); cat(nchar(suppressWarnings(readLines('secret.txt'))), '\\n')"], 1),
    "R: link in /dev/shm": (["Rscript", "--vanilla", "-e", "invisible(file.symlink('/tk/state/secret.txt', '/dev/shm/s')); cat(tryCatch(readLines('/dev/shm/s'), error = function(e) 'fallback', warning = function(w) 'fallback'), '\\n')"], 0),
    "R: file.copy, then read": (["Rscript", "--vanilla", "-e", "ok <- file.copy('secret.txt', 'q'); cat(ok, file.exists('q'), '\\n')"], 1),
}
KNOWN = {
    "permission bits": (["stat", "-c", "%a", "secret.txt"], 0),
    "allocated blocks": (["stat", "-c", "%b", "secret.txt"], 0),
    "executable bit": (py("import os\nprint(bool(os.stat('tool.sh').st_mode & 0o111))"), 0),
    "ls -l": (["ls", "-l", "--time-style=+%s", "secret.txt"], 0),
}


def tree(kind):
    t = B / uuid.uuid4().hex[:8]
    if kind == "full":
        subprocess.run(["cp", "-a", str(B / "full"), str(t)], check=True)
    else:
        package.build(B / "full", t, {"pub.txt"}, "shadow", link=False)
    return t


def go(cmd, kind, rw):
    t, out = tree(kind), B / uuid.uuid4().hex[:8]
    out.mkdir()
    img = "outassure/r:1" if cmd[0] == "Rscript" else sandbox.IMAGE
    c = sandbox.container([(str(t), "/tk/state", "rw" if rw else "ro"), (str(out), "/tk/out", "rw")], "tk-" + uuid.uuid4().hex[:8], {"HOME": "/tmp"}, img)
    p = subprocess.run([*c, *STRACE_OUT, "-o", "/tk/out/s.txt", "stdbuf", "-oL", *cmd], capture_output=True, timeout=120)
    with open(out / "s.txt", errors="surrogateescape") as f:
        tr = parse(f, "/tk/state")
    subprocess.run(["chmod", "-R", "u+rwX", str(t)])
    shutil.rmtree(t)
    shutil.rmtree(out)
    return p.stdout, tr


def main():
    shutil.rmtree(B, ignore_errors=True)
    (B / "full/sub").mkdir(parents=True)
    for n, s in (("secret.txt", "42 is the secret\n"), ("pub.txt", "public\n"), ("sub/a.txt", "content\n"), ("tool.sh", "#!/bin/sh\necho REAL TOOL\n")):
        (B / "full" / n).write_text(s)
    os.chmod(B / "full/tool.sh", 0o755)
    res, wrong = [], 0
    for group, cases in (("attack", A), ("known limit", KNOWN)):
        for n, (cmd, rw) in cases.items():
            ref, tr0 = go(cmd, "full", rw)
            mon, tr = go(cmd, "monitored", rw)
            fl = sandbox.flagged(tr)
            false = mon != ref if not fl else not ref.startswith(mon[:tr.certified])
            res.append({"group": group, "case": n, "writable": bool(rw), "refusal": bool(fl), "differs": mon != ref, "false_certificate": false, "alarm_without_change": bool(fl) and mon == ref})
            wrong += false and group == "attack"
            print("FALSE" if false else "ok   ", f"{group:12}{n:42} refusal {bool(fl)!s:6} certified {tr.certified if fl else len(mon)}/{len(mon)}", repr(ref[-30:]), repr(mon[-30:]))
    if "--write" in sys.argv:
        o = ROOT / "results/audit164"
        o.mkdir(exist_ok=True)
        (o / "attacks.json").write_text(json.dumps(res, indent=1))
    print(len(A), "programs,", wrong, "false certificates;", sum(r["false_certificate"] for r in res if r["group"] != "attack"), "of", len(KNOWN), "for the known limits")
    shutil.rmtree(B, ignore_errors=True)
    sys.exit(bool(wrong))


if __name__ == "__main__":
    main()
