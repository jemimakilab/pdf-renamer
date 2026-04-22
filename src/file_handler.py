"""Safe file operations: collision-resistant rename and copy."""
from __future__ import annotations

import logging
import shutil
from pathlib import Path

logger = logging.getLogger(__name__)


def unique_target_path(directory: Path, filename: str) -> Path:
    """Return a path in `directory` for `filename` that does not yet exist.

    If the plain filename is free, return it. Otherwise append `_1`, `_2`, ...
    before the extension.
    """
    target = directory / filename
    if not target.exists():
        return target

    stem = target.stem
    suffix = target.suffix
    counter = 1
    while True:
        candidate = directory / f"{stem}_{counter}{suffix}"
        if not candidate.exists():
            return candidate
        counter += 1


def save_with_name(source: Path, target_dir: Path, filename: str) -> Path:
    """Copy `source` to `target_dir` under `filename`, avoiding collisions.

    The source file is not deleted.
    """
    target_dir.mkdir(parents=True, exist_ok=True)
    target = unique_target_path(target_dir, filename)
    shutil.copy2(source, target)
    logger.info("Saved %s -> %s", source.name, target)
    return target


def list_pdfs(directory: Path) -> list[Path]:
    """Return sorted list of PDF files (case-insensitive) in `directory`."""
    if not directory.exists() or not directory.is_dir():
        return []
    return sorted(
        p for p in directory.iterdir()
        if p.is_file() and p.suffix.lower() == ".pdf"
    )
