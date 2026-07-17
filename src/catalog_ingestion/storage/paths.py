"""Filesystem path confinement helpers."""

from __future__ import annotations

from pathlib import Path


class PathSafetyError(ValueError):
    """Raised when a path would escape an approved root."""


def safe_relative_path(relative_ref: str | Path) -> Path:
    raw = str(relative_ref)
    if "://" in raw:
        raise PathSafetyError("URL-shaped paths are not accepted")
    candidate = Path(raw)
    if candidate.is_absolute() or raw.startswith(("/", "\\")):
        raise PathSafetyError("absolute paths are not accepted")
    if not candidate.parts or ".." in candidate.parts:
        raise PathSafetyError("parent traversal is not accepted")
    return Path(*candidate.parts)


def confined_path(root: Path, relative_ref: str | Path) -> Path:
    root = root.resolve()
    relative = safe_relative_path(relative_ref)
    candidate = (root / relative).resolve()
    if candidate != root and root not in candidate.parents:
        raise PathSafetyError("path resolved outside the approved root")
    return candidate


def ensure_safe_parent(root: Path, relative_ref: str | Path) -> Path:
    target = confined_path(root, relative_ref)
    current = root.resolve()
    for part in safe_relative_path(relative_ref).parts[:-1]:
        current = current / part
        if current.exists() and current.is_symlink():
            raise PathSafetyError("symbolic link encountered in output path")
    target.parent.mkdir(parents=True, exist_ok=True)
    return target
