"""Project specification: tasks, claims and research-state layout (``spec.yaml``).

The specification is validated with Pydantic; ``schemas/outassure.schema.json`` is
generated from these models (``outassure schema``).
"""
from __future__ import annotations

from pathlib import Path
import math
from typing import Literal

import yaml
from pydantic import BaseModel, Field, model_validator

ClaimKind = Literal["exact", "tolerance", "threshold", "reproduce", "compare"]
Expectation = Literal["equivalent", "improved", "degraded", "noninferior", "holds"]


class Replicates(BaseModel):
    min: int = 1
    max: int = 1
    seed_base: int = 0


class TaskSpec(BaseModel):
    id: str
    fn: str = Field(description="'module:function' resolved against the harness/state roots")
    config: dict = Field(default_factory=dict)
    needs: list[str] = Field(default_factory=list)
    replicates: Replicates = Field(default_factory=Replicates)
    device: Literal["cpu", "gpu"] = "cpu"
    cost_hint: float = 1.0
    declared_inputs: list[str] = Field(default_factory=list,
                                       description="author-declared data paths (used by file-level baselines and as a fallback)")
    timeout: float = 3600.0

    @property
    def stochastic(self) -> bool:
        return self.replicates.max > 1


class MetricRef(BaseModel):
    task: str
    key: str
    range: tuple[float, float] | None = None  # declared bounds of the metric; enables the non-asymptotic verifier


class Reference(BaseModel):
    """What a claim is compared against.

    * ``value`` (+ optional ``se``/``n``/``sd``): a published number.
    * ``state``: a frozen research state whose recorded runs form the reference sample.
    * ``task``/``key``: another metric in the *same* state (for within-study comparisons, e.g. ablations).
    """
    value: float | list | str | None = None
    se: float | None = None
    sd: float | None = None
    n: int | None = None
    state: str | None = None
    task: str | None = None
    key: str | None = None
    sample_file: str | None = None  # archived raw results (.npy/.csv) relative to the state directory
    sample_stat: str | None = None  # reduction per archived replicate: rowmean | rowmean_last20 | value
    precision: float | None = None  # reporting precision of ``value``; default: inferred from its written digits
    range: tuple[float, float] | None = None  # definitional bounds of reference replicates, independent of metric.range

    @model_validator(mode="after")
    def _summary_metadata(self):
        for name in ("sd", "se"):
            value = getattr(self, name)
            if value is not None and (not math.isfinite(value) or value < 0):
                raise ValueError(f"reference {name} must be finite and nonnegative")
        if self.n is not None and self.n <= 0:
            raise ValueError("reference n must be positive")
        if self.sd is not None and self.n is None:
            raise ValueError("reference sd requires a positive n")
        return self


class ClaimSpec(BaseModel):
    id: str
    statement: str
    kind: ClaimKind
    metric: MetricRef
    reference: Reference = Field(default_factory=Reference)
    expect: Expectation = "equivalent"
    direction: Literal["higher", "lower"] = "higher"
    margin: float = 0.0  # delta in metric units; threshold/holds with delta > 0 means noninferiority (D50)
    abs_tol: float = 0.0
    rel_tol: float = 0.0
    alpha: float = 0.05
    importance: float = 1.0
    source: str = ""  # where the claim comes from (paper table/figure)

    @model_validator(mode="after")
    def _check(self):
        if self.kind in ("reproduce", "compare", "threshold") and self.margin < 0:
            raise ValueError("margin must be >= 0")
        return self


class ProjectSpec(BaseModel):
    project: str
    title: str = ""
    domain: str = ""
    roots: dict[str, str] = Field(description="label -> directory with code (relative to spec file or state)")
    data_roots: dict[str, str] = Field(default_factory=dict)
    harness: str = "harness"
    config: dict = Field(default_factory=dict)
    tasks: list[TaskSpec]
    claims: list[ClaimSpec] = Field(default_factory=list)
    upstream: dict = Field(default_factory=dict)  # provenance of the frozen reference (repo, commit, doi, license)

    @model_validator(mode="after")
    def _check_refs(self):
        ids = {t.id for t in self.tasks}
        if len(ids) != len(self.tasks):
            raise ValueError("duplicate task ids")
        for t in self.tasks:
            for n in t.needs:
                if n not in ids:
                    raise ValueError(f"task {t.id} needs unknown task {n}")
        cids = set()
        for c in self.claims:
            if c.id in cids:
                raise ValueError(f"duplicate claim id {c.id}")
            cids.add(c.id)
            if c.metric.task not in ids:
                raise ValueError(f"claim {c.id} refers to unknown task {c.metric.task}")
            if c.reference.task and c.reference.task not in ids:
                raise ValueError(f"claim {c.id} reference refers to unknown task {c.reference.task}")
        return self

    def task(self, tid: str) -> TaskSpec:
        for t in self.tasks:
            if t.id == tid:
                return t
        raise KeyError(tid)

    def evidence_tasks(self, claim: ClaimSpec) -> list[str]:
        """Tasks whose outputs a claim's verdict depends on (metric task, reference task, and their ancestors)."""
        roots = [claim.metric.task] + ([claim.reference.task] if claim.reference.task else [])
        seen: list[str] = []
        stack = list(roots)
        while stack:
            t = stack.pop()
            if t in seen:
                continue
            seen.append(t)
            stack.extend(self.task(t).needs)
        return seen

    def topo_order(self) -> list[str]:
        order, done = [], set()

        def visit(t):
            if t in done:
                return
            for n in self.task(t).needs:
                visit(n)
            done.add(t)
            order.append(t)

        for t in self.tasks:
            visit(t.id)
        return order


def load_spec(path: str | Path) -> ProjectSpec:
    path = Path(path)
    data = yaml.safe_load(path.read_text())
    return ProjectSpec(**data)
