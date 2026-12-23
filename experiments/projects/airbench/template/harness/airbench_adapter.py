"""Harness for airbench94 (Jordan 2024): one training run per replicate.

Loads the paper script by path (whichever layout the state has), seeds torch, records both the
no-TTA and TTA test accuracies of the same trained model, and lets forks/configs override
hyperparameters through the tracked task config.
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path


def _load(src: Path):
    for rel in ("legacy/airbench94.py", "airbench94.py"):
        p = src / rel
        if p.exists():
            spec = importlib.util.spec_from_file_location("airbench94_mod", p)
            mod = importlib.util.module_from_spec(spec)
            sys.modules["airbench94_mod"] = mod
            spec.loader.exec_module(mod)
            return mod
    raise FileNotFoundError("airbench94.py not found")


def train(cfg, ctx):
    import torch

    torch.manual_seed(ctx.seed)
    torch.cuda.manual_seed_all(ctx.seed)
    mod = _load(ctx.root("src"))
    if "tta_level" in cfg:
        mod.hyp["net"]["tta_level"] = cfg["tta_level"]  # all versions keep hyp['net']['tta_level']
    if "epochs" in cfg:
        mod.hyp["opt"]["train_epochs"] = cfg["epochs"]
    captured = {}
    orig_ptd = mod.print_training_details  # present in every version of the paper script

    def print_training_details(variables, is_final_entry):  # observe main()'s logged locals
        if variables.get("val_acc") is not None:
            captured["val_acc"] = variables["val_acc"]
        return orig_ptd(variables, is_final_entry)

    mod.print_training_details = print_training_details
    os.chdir(ctx.root("src").parent)  # 'cifar10' (relative path in the script) -> state data link
    out = mod.main(ctx.replicate)
    return {"acc_tta": float(out), "acc_notta": float(captured.get("val_acc", float("nan"))),
            "tta_level": int(mod.hyp["net"]["tta_level"])}
