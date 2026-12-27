"""Shared helpers for the control suite.

The suite runs on the Python standard library only, so the pipeline adds no dependency of its
own to the repository. It reads the repository's own files, and a negative case works on a
copy in a temporary directory: nothing here writes to the checkout.
"""

from __future__ import annotations

import importlib.util
import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def load_module(relative_path: str):
    """Import a pipeline script by its path in the repository."""
    path = REPO_ROOT / relative_path
    name = "docs_pipeline_" + relative_path.replace("/", "_").replace(".", "_")
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:  # pragma: no cover - a missing file is the failure
        raise AssertionError(f"cannot load {relative_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def copy_workflows(destination: Path) -> Path:
    """Copy .github/workflows into a temporary root, returning that root."""
    source = REPO_ROOT / ".github" / "workflows"
    target = destination / ".github" / "workflows"
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, target, dirs_exist_ok=True)
    return destination


def replace_once(path: Path, old: str, new: str) -> None:
    """Replace one exact occurrence, failing loudly when the text has moved."""
    text = path.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise AssertionError(f"expected exactly one occurrence of {old!r} in {path.name}")
    path.write_text(text.replace(old, new), encoding="utf-8")
