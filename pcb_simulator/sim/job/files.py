"""Read and write ``job.json``."""

from __future__ import annotations

import json
from pathlib import Path


def write_job(directory: str | Path, job: dict) -> Path:
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "job.json"
    path.write_text(json.dumps(job), encoding="utf-8")
    return path


def load_job(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))
