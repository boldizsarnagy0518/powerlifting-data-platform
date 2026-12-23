"""Read and append release_log.csv, the public list of releases that passed every check."""

import csv
from pathlib import Path

from pipeline.release_check import COUNT_FIELDS, RATE_FIELDS

FIELDS = [
    *("release_id", "release_date", "revision", "sha256", "size_bytes"),
    *COUNT_FIELDS,
    *RATE_FIELDS,
]


def read_log(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def append_release(path: Path, release: dict) -> bool:
    """Add the release if it is not in the log yet. Return True if a line was added."""
    entries = read_log(path)
    if any(entry["release_id"] == release["release_id"] for entry in entries):
        return False
    entries.append({field: release[field] for field in FIELDS})
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(entries)
    return True
