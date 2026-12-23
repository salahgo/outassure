"""Takeover packages: partial copies of a research state that stay faithful, or say they are not, when edited.

record    system-call trace of one task execution (content reads, metadata reads, denied reads, network)
package   build a partial tree: kept files, shadows (name, size, mtime, digest; no content) or nothing
sandbox   run a task with only a package visible, and classify the outcome
inherit   decide which recorded evidence survives an edit, from the manifest alone
plan      cheapest package for a declared class of edits (minimum cut)
"""
import os as _os
from pathlib import Path as _Path

WORK = _Path(_os.environ.get("OUTASSURE_WORK") or _Path(__file__).resolve().parents[2] / "work")  # downloads, libraries, raw traces


def workdir(name: str) -> _Path:
    return WORK / name


def user() -> str:
    """Containers run as the calling user, so that placeholders are refused and files stay removable."""
    return f"{_os.getuid()}:{_os.getgid()}"
