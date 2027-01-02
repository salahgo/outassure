"""Run one task with only a package (and an operating-system base image) visible, in a container without network."""
from __future__ import annotations

import json
import os
import subprocess
import time
import uuid
from pathlib import Path

from .record import BASE_IMAGE, STRACE, Trace, concerns_package, parse_file

SRC = str(Path(__file__).resolve().parents[1])
STATE = "/tk/state"
OUT = "/tk/out"
IMAGE = "outassure/base:1"


def container(mounts: list[tuple[str, str, str]], name: str, env: dict, image: str = IMAGE, gpu: str = "",
              cwd: str = STATE) -> list[str]:
    """``docker run`` prefix: no network, no capabilities, unprivileged user; mounts are (host, inside, "ro"|"rw")."""
    for _, inside, _ in mounts:
        if (inside.rstrip("/") + "/").startswith(BASE_IMAGE):
            raise ValueError(f"{inside}: refusals below {BASE_IMAGE} are ignored, nothing may be mounted there")
    a = ["docker", "run", "--rm", "--name", name, "--network", "none", "--cap-drop", "ALL", "--shm-size", "4g",
         "--security-opt", "no-new-privileges", "-u", f"{os.getuid()}:{os.getgid()}", "--tmpfs", "/tmp:exec", "-w", cwd]
    if gpu:
        a += ["--gpus", f"device={gpu}"]
    for k, v in env.items():
        a += ["-e", f"{k}={v}"]
    for h, s, m in [(SRC, SRC, "ro"), *mounts]:
        a += ["-v", f"{h}:{s}:{m}"]
    return [*a, image]


def run(job: dict, mounts, python: str, out_dir: str | Path, env: dict, timeout: float, trace: bool = True,
        image: str = IMAGE, gpu: str = "") -> dict:
    """Execute ``job`` (outassure.tracing.worker format) and return {status, outputs, error, trace, wall_s}."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    job = {**job, "result_path": f"{OUT}/result.json"}
    (out / "job.json").write_text(json.dumps(job))
    for f in ("result.json", "strace.txt"):
        (out / f).unlink(missing_ok=True)
    e = {"PATH": "/usr/bin:/bin", "HOME": "/tmp", "LANG": "C.UTF-8", "PYTHONPATH": SRC,
         "PYTHONDONTWRITEBYTECODE": "1", "OUTASSURE_NO_TRACE": "1", "PYTHONHASHSEED": str(job["seed"]), **env}
    name = f"tk-{os.getpid()}-{uuid.uuid4().hex[:10]}"
    cmd = [*container([*mounts, (str(out), OUT, "rw")], name, e, image, gpu),
           *(STRACE + ["-o", f"{OUT}/strace.txt"] if trace else []), python, "-m", "outassure.tracing.worker", f"{OUT}/job.json"]
    t0 = time.perf_counter()
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, errors="replace")
        err = p.stderr[-3000:]
    except subprocess.TimeoutExpired:
        err = "timeout"
        subprocess.run(["docker", "kill", name], capture_output=True)
    wall = time.perf_counter() - t0
    r = {"status": "crash", "outputs": {}, "error": err}
    if (out / "result.json").exists():
        d = json.loads((out / "result.json").read_text())
        r = {"status": d["status"], "outputs": d["outputs"], "error": d["error"]}
    r["wall_s"] = wall
    tr = parse_file(out / "strace.txt", STATE) if trace else Trace()
    r["trace"] = tr
    return r


def flagged(tr: Trace) -> list[str]:
    """Refused accesses that may concern a shadow.

    A program can reach a shadow under another name, for example through a symbolic link it creates in /tmp, so a refusal
    counts wherever it occurs, except in the read-only base image, which cannot refer to the package (D140 A5).
    """
    f = sorted(p for p in tr.denied if concerns_package(p))
    return f + (["<unresolved relative path>"] if tr.unresolved else []) + (["<empty trace>"] if tr.calls == 0 else [])
