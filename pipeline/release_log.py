"""Read and append release_log.csv, the public list of releases that passed every check."""

import csv
from pathlib import Path

from pipeline.release_check import COUNT_FIELDS, EXCLUSION_FIELDS, RATE_FIELDS

FIELDS = [
    *("release_id", "release_date", "revision", "sha256", "size_bytes", "rules"),
    *COUNT_FIELDS,
    *RATE_FIELDS,
    *EXCLUSION_FIELDS,
]


def read_log(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as file:
        # A log from before a column was added has no value for it.
        return [dict.fromkeys(FIELDS) | line for line in csv.DictReader(file)]


def previous_release_id(path: Path, release_id: str) -> str | None:
    """The release published before this one. Ids cannot tell: two can have the same date."""
    release_ids = [entry["release_id"] for entry in read_log(path)]
    if release_id in release_ids:
        release_ids = release_ids[: release_ids.index(release_id)]
    return release_ids[-1] if release_ids else None


def append_release(path: Path, release: dict) -> bool:
    """Add the release, or the same release counted with new rules. Return True if added."""
    entries = read_log(path)
    line = (release["release_id"], release["rules"])
    if any((entry["release_id"], entry["rules"]) == line for entry in entries):
        return False
    entries.append({field: release[field] for field in FIELDS})
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(entries)
    return True
