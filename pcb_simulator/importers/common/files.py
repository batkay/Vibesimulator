"""Walk an extracted job or archive."""

from __future__ import annotations

from pathlib import Path


def walk_dirs(path: Path):
    """Yield (folder, child folder names, file names). Unlike os.walk this never follows a symlink out of the extract."""
    stack = [path]
    while stack:
        current = stack.pop()
        try:
            children = list(current.iterdir())
        except OSError:
            continue
        folders = [child for child in children if child.is_dir() and not child.is_symlink()]
        yield current, [child.name for child in folders], [child.name for child in children if child.is_file()]
        stack.extend(folders)
