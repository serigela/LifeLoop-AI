"""Batch preparation with bounded local input and explicit meeting IDs."""
from pathlib import Path
from workflow.parser import parse_notes


def prepare_batch(directory):
    directory = Path(directory)
    if not directory.is_dir():
        raise ValueError("batch input must be a directory")
    paths = sorted(p for p in directory.glob("*.txt") if p.is_file() and not p.is_symlink())
    if len(paths) > 100:
        raise ValueError("batch supports at most 100 text files")
    items, warnings = [], []
    for path in paths:
        if path.stat().st_size > 400_000:
            raise ValueError(f"{path.name}: file too large")
        parsed = parse_notes(path.stem, path.read_text(encoding="utf-8-sig"))
        items.extend(parsed.items)
        warnings.extend(f"{path.name}: {message}" for message in parsed.warnings)
    return items, warnings
