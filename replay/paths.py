"""Keep investigation file access in the unsealed data boundary."""

from pathlib import Path


def investigation_path(path: Path) -> Path:
    protected = {"sealed", ".env"}
    if any(part.casefold() in protected for part in path.parts):
        raise ValueError("Investigation paths cannot point to protected data")
    resolved = path.resolve()
    if any(part.casefold() in protected for part in resolved.parts):
        raise ValueError("Investigation paths cannot point to protected data")
    return resolved
