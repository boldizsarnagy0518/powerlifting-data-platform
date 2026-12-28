"""Step 1: download the newest bulk file, check it and store it as Parquet.

Run with: uv run python -m pipeline.ingest

The current Parquet file is replaced only after every check has passed, so a broken
download never overwrites the last good one. Running the step twice is safe: the second
run sees that the server still has the same file and stops.
"""

import hashlib
import json
import re
import shutil
import urllib.request
import zipfile
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import duckdb

from pipeline import config
from pipeline.release_check import is_new_baseline
from pipeline.release_log import previous_release_id, read_log
from pipeline.schema import COLUMNS

# Example: openpowerlifting-2026-12-19/openpowerlifting-2026-12-19-ff7206c5.csv
CSV_NAME = re.compile(r"openpowerlifting-(\d{4}-\d{2}-\d{2})-([0-9a-f]+)\.csv$")

MIN_ROWS = 3_000_000  # the full file had 4.1 million rows in December 2026
MAX_ROW_LOSS = 0.01  # a new release may not lose more than 1% of the rows


class BadReleaseError(Exception):
    """The downloaded file must not be used."""


def get_etag(url: str) -> str | None:
    """Ask the server for the file's version tag without downloading the file."""
    request = urllib.request.Request(url, method="HEAD")
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.headers.get("ETag")


def download(url: str, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url, timeout=60) as response, target.open("wb") as file:
        shutil.copyfileobj(response, file, length=1024 * 1024)


def sha256_of(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def find_csv(archive: zipfile.ZipFile) -> tuple[str, str, str]:
    """Return the CSV member name, the release date and the revision."""
    matches = [(name, CSV_NAME.search(name)) for name in archive.namelist()]
    matches = [(name, match) for name, match in matches if match]
    if len(matches) != 1:
        raise BadReleaseError(f"Expected one results CSV in the zip, found {len(matches)}")
    name, match = matches[0]
    return name, match.group(1), match.group(2)


def check_header(header_line: str) -> None:
    header = header_line.strip().split(",")
    missing = [column for column in COLUMNS if column not in header]
    if missing:
        raise BadReleaseError(f"Columns missing from the file: {missing}")
    if header != list(COLUMNS):
        raise BadReleaseError(f"Columns were added or moved, review schema.py: {header}")


def convert_to_parquet(csv_file: Path, parquet_file: Path) -> None:
    """Convert with strict types. A value that does not fit its type raises an error."""
    # The documentation says that quotes and commas inside a field are not allowed.
    # source_row_number lets us trace every result back to its line in the raw file.
    try:
        with duckdb.connect() as connection:
            connection.execute(
                f"""
                copy (
                    select row_number() over () as source_row_number, *
                    from read_csv(
                        '{csv_file.as_posix()}',
                        columns = {COLUMNS}, header = true, auto_detect = false,
                        delim = ',', quote = '', escape = '', nullstr = ''
                    )
                ) to '{parquet_file.as_posix()}' (format parquet, compression zstd)
                """
            )
    except (duckdb.ConversionException, duckdb.InvalidInputException) as error:
        # DuckDB's message quotes the whole CSV line, with the lifter's name. The logs of a
        # public repository are public, so only the position is kept ("from None" hides the rest).
        line = re.search(r"Line: (\d+)", str(error))
        column = re.search(r'column "(\w+)"', str(error))
        raise BadReleaseError(
            "The CSV does not match the expected types, "
            f"line {line.group(1) if line else '?'}, column {column.group(1) if column else '?'}"
        ) from None


def check_content(
    parquet_file: Path, release_date: str, previous: dict | None, min_rows: int
) -> int:
    """Check the size and dates of the release. Return the row count."""
    with duckdb.connect() as connection:
        rows, last_meet = connection.execute(
            f"select count(*), max(Date) from read_parquet('{parquet_file.as_posix()}')"
        ).fetchone()
    if rows < min_rows:
        raise BadReleaseError(f"Only {rows:,} rows, expected at least {min_rows:,}")
    released = date.fromisoformat(release_date)
    if released > datetime.now(UTC).date() + timedelta(days=1):
        raise BadReleaseError(f"Release {release_date} is more than one day in the future (UTC)")
    if last_meet > released:
        raise BadReleaseError(f"Meet date {last_meet} is after the release date {release_date}")
    if previous:
        if release_date < previous["release_date"]:
            raise BadReleaseError(
                f"Release {release_date} is older than the last good one, "
                f"{previous['release_date']}"
            )
        fewest = int(previous["row_count"]) * (1 - MAX_ROW_LOSS)
        if rows < fewest and not is_new_baseline():
            raise BadReleaseError(f"Row count fell from {int(previous['row_count']):,} to {rows:,}")
    return rows


def ingest_zip(zip_file: Path, etag: str | None = None, min_rows: int = MIN_ROWS) -> dict:
    """Check a downloaded zip and make it the current release. Return its manifest."""
    work_dir = config.DATA_DIR / "incoming"
    shutil.rmtree(work_dir, ignore_errors=True)
    work_dir.mkdir(parents=True)

    try:
        with zipfile.ZipFile(zip_file) as archive:
            name, release_date, revision = find_csv(archive)
            csv_file = work_dir / "results.csv"
            with archive.open(name) as source, csv_file.open("wb") as target:
                shutil.copyfileobj(source, target, length=1024 * 1024)  # also checks the CRC
    except zipfile.BadZipFile as error:
        raise BadReleaseError(f"The zip file is damaged: {error}") from error

    with csv_file.open(encoding="utf-8") as file:
        check_header(file.readline())

    parquet_file = work_dir / "results.parquet"
    convert_to_parquet(csv_file, parquet_file)
    log = read_log(config.RELEASE_LOG)
    rows = check_content(parquet_file, release_date, log[-1] if log else None, min_rows)

    release_id = f"{release_date}-{revision}"
    manifest = {
        "release_id": release_id,
        "previous_release_id": previous_release_id(config.RELEASE_LOG, release_id),
        "release_date": release_date,
        "revision": revision,
        "sha256": sha256_of(zip_file),
        "size_bytes": zip_file.stat().st_size,
        "row_count": rows,
        "etag": etag,
        "ingested_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }

    # Everything passed: replace the current release.
    config.CURRENT_DIR.mkdir(parents=True, exist_ok=True)
    config.RAW_DIR.mkdir(parents=True, exist_ok=True)
    parquet_file.replace(config.RESULTS_FILE)
    config.MANIFEST_FILE.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    zip_file.replace(config.RAW_DIR / f"{release_id}.zip")
    shutil.rmtree(work_dir)
    return manifest


def main() -> None:
    etag = get_etag(config.SOURCE_URL)
    if config.MANIFEST_FILE.exists() and config.RESULTS_FILE.exists():
        current = json.loads(config.MANIFEST_FILE.read_text(encoding="utf-8"))
        if etag and etag == current["etag"]:
            print(f"Release {current['release_id']} is already the current one, nothing to do.")
            return

    zip_file = config.RAW_DIR / "download.part"
    print("Downloading about 170 MB ...")
    download(config.SOURCE_URL, zip_file)
    manifest = ingest_zip(zip_file, etag)
    print(f"Ingested release {manifest['release_id']}: {manifest['row_count']:,} rows")


if __name__ == "__main__":
    main()
