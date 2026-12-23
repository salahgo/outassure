"""Execute one task replicate under dependency tracing (run as ``python -m outassure.tracing.worker job.json``).

Each replicate runs in a fresh interpreter so that (i) tracing starts before any
project import, (ii) module-level state cannot leak between replicates and
(iii) GPU/CPU placement is controlled by the parent via environment variables.
"""
from __future__ import annotations

import importlib
import json
import os
import sys
import time
import traceback
from pathlib import Path


class Context:
    def __init__(self, job: dict):
        self.seed = job["seed"]
        self.replicate = job["replicate"]
        self.device = job.get("device", "cpu")
        self.out_dir = Path(job["out_dir"])
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self._inputs = job.get("inputs", {})
        self.data_roots = job.get("data_roots", {})
        self.roots = job.get("roots", {})

    def input(self, task_id: str) -> dict:
        """Outputs (metrics + artifact paths) of an upstream task this task ``needs``."""
        return self._inputs[task_id]

    def artifact(self, name: str) -> Path:
        return self.out_dir / name

    def data(self, label: str, *parts: str) -> Path:
        return Path(self.data_roots[label]).joinpath(*parts)

    def root(self, label: str) -> Path:
        return Path(self.roots[label])


# variables set per replicate/GPU by the runner itself, or by outassure: not dependencies of the research state
RUNNER_CONTROLLED = {"PYTHONHASHSEED", "CUDA_VISIBLE_DEVICES", "PYTHONPATH", "PYTHONDONTWRITEBYTECODE"}
_ENV_ACTIVE = [True]


def _install_env_recorder(log: dict):
    """Record environment variables read by Python code during the task (workplan T3)."""
    cls = type(os.environ)
    orig_get, orig_contains = cls.__getitem__, cls.__contains__
    orig_set, orig_del = cls.__setitem__, cls.__delitem__
    written: set[str] = set()  # set by the task before it read them: not inputs of the research state (D34)

    def watched(key):
        return _ENV_ACTIVE[0] and isinstance(key, str) and not key.startswith("OUTASSURE") and key not in written

    def getitem(self, key):
        try:
            val = orig_get(self, key)
        except KeyError:
            if watched(key):
                log.setdefault(key, None)
            raise
        if watched(key):
            log.setdefault(key, val)
        return val

    def contains(self, key):
        r = orig_contains(self, key)
        if watched(key):
            log.setdefault(key, orig_get(self, key) if r else None)
        return r

    def setitem(self, key, value):
        if watched(key) and key not in log:
            written.add(key)
        return orig_set(self, key, value)

    def delitem(self, key):
        if watched(key) and key not in log:
            written.add(key)
        return orig_del(self, key)

    cls.__getitem__, cls.__contains__ = getitem, contains
    cls.__setitem__, cls.__delitem__ = setitem, delitem


def main(job_path: str):
    job = json.loads(Path(job_path).read_text())
    roots = job["roots"]
    data_roots = job.get("data_roots", {})
    # Tracing must start before any project module is imported.
    from outassure.tracing.tracer import Tracer, TrackedConfig, environment_footprint

    tracer = Tracer(list(roots.values()), list(data_roots.values()))
    env_reads: dict[str, str | None] = {}
    if os.environ.get("OUTASSURE_NO_TRACE") != "1":  # untraced mode disables every instrument (Q1 overhead)
        _install_env_recorder(env_reads)
    for p in [job["harness_dir"], *roots.values()]:
        if p not in sys.path:
            sys.path.insert(0, p)
    cfg_log: set[str] = set()
    cfg = TrackedConfig(job.get("config", {}), cfg_log)
    ctx = Context(job)
    status, error, outputs = "ok", None, {}
    trace = os.environ.get("OUTASSURE_NO_TRACE") != "1"  # E7 overhead measurement only
    if trace:
        tracer.start()
    t0 = time.perf_counter()
    try:
        mod_name, fn_name = job["fn"].split(":")
        os.chdir(job.get("cwd") or job["out_dir"])
        mod = importlib.import_module(mod_name)
        res = getattr(mod, fn_name)(cfg, ctx)
        outputs = dict(res or {})
    except Exception as exc:  # recorded, not raised: execution failure is a verdict input
        status, error = "error", "".join(traceback.format_exception(exc))[-4000:]
    elapsed = time.perf_counter() - t0
    if trace:
        tracer.stop()
    _ENV_ACTIVE[0] = False
    if any(m in sys.modules for m in ("numpy", "scipy", "torch")):
        # BLAS/OpenMP read their thread-count variables from C (invisible to Python): implicit dependencies
        for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
            env_reads.setdefault(v, os.environ.get(v))
    env = environment_footprint()
    imports = sorted({m.split(".")[0] for m in list(sys.modules) if m and not m.startswith("_")} - {"outassure"})
    compiled = tracer.compiled_project_modules()
    result = {
        "job": {k: job[k] for k in ("state", "task", "replicate", "seed", "fn") if k in job},
        "status": status,
        "error": error,
        "runtime_s": elapsed,
        "resources": _resources(),
        "outputs": _jsonable(outputs),
        "footprint": {
            "code_objects": sorted([f, q] for f, q in tracer.code),
            "module_lines": sorted([f, l] for f, l in tracer.module_lines),
            "reads": sorted(tracer.reads),  # reads of files this task had not written before (D124)
            "imported_sources": sorted(tracer.imported_sources),
            "writes": sorted(tracer.writes),
            "listings": sorted(tracer.listings),
            "real_paths": {k: v for k, v in tracer.real.items() if k in tracer.reads or k in tracer.listings},
            "config_keys": sorted(cfg_log),
            "env": env,
            "env_vars": {k: env_reads[k] for k in sorted(env_reads) if k not in RUNNER_CONTROLLED},
            "imports": imports,
            "opaque": tracer.opaque_events[:50],
            "compiled_project_modules": compiled,
        },
    }
    Path(job["result_path"]).write_text(json.dumps(result))


def _resources() -> dict:
    """CPU time and peak resident memory of this worker process (Q1 end-to-end accounting)."""
    try:
        import resource
        ru = resource.getrusage(resource.RUSAGE_SELF)
        return {"cpu_s": ru.ru_utime + ru.ru_stime, "maxrss_mb": ru.ru_maxrss / 1024.0}
    except Exception:
        return {}


def _jsonable(x):
    try:
        import numpy as np

        if isinstance(x, np.generic):
            return x.item()
        if isinstance(x, np.ndarray):
            return x.tolist()
    except ImportError:
        pass
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    if hasattr(x, "item") and callable(x.item):
        try:
            return x.item()
        except Exception:
            pass
    if isinstance(x, Path):
        return str(x)
    return x


if __name__ == "__main__":
    main(sys.argv[1])
