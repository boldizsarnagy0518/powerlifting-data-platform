"""Read and append release_log.csv, the public list of releases that passed every check."""

import csv
from pathlib import Path

FIELDS = ["release_id", "release_date", "revision", "sha256", "size_bytes", "row_count"]


def read_log(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def append_release(path: Path, manifest: dict) -> bool:
    """Add the release if it is not in the log yet. Return True if a line was added."""
    entries = read_log(path)
    if any(entry["release_id"] == manifest["release_id"] for entry in entries):
        return False
    entries.append({field: manifest[field] for field in FIELDS})
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(entries)
    return True
