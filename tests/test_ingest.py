import hashlib
import json
import traceback
from datetime import UTC, datetime, timedelta

import duckdb
import pytest

from pipeline import config, ingest
from pipeline.release_log import FIELDS, append_release
from pipeline.schema import COLUMNS
from tests.conftest import make_zip, result

ROWS = [result("Test Lifter 1"), result("Test Lifter 2", Squat3Kg="-200", Place="2")]


def ingest_rows(workspace, rows, release="2024-01-13-aaa111", min_rows=1):
    return ingest.ingest_zip(make_zip(workspace / "new.zip", rows, release), min_rows=min_rows)


def current_rows() -> list[tuple]:
    query = f"select source_row_number, Name, Squat3Kg from '{config.RESULTS_FILE.as_posix()}'"
    return duckdb.execute(query).fetchall()


def test_good_release_is_stored_with_its_manifest(workspace):
    zip_file = make_zip(workspace / "new.zip", ROWS)
    sha256 = hashlib.sha256(zip_file.read_bytes()).hexdigest()
    size = zip_file.stat().st_size

    manifest = ingest.ingest_zip(zip_file, min_rows=1)

    assert manifest["release_id"] == "2024-01-13-aaa111"
    assert manifest["release_date"] == "2024-01-13"
    assert manifest["revision"] == "aaa111"
    assert manifest["previous_release_id"] is None
    assert (manifest["sha256"], manifest["size_bytes"]) == (sha256, size)
    assert json.loads(config.MANIFEST_FILE.read_text()) == manifest
    # A missed lift stays negative, and row 1 is the first line after the header.
    assert current_rows() == [(1, "Test Lifter 1", 200), (2, "Test Lifter 2", -200)]


def test_ingesting_the_same_file_twice_gives_the_same_data(workspace):
    ingest_rows(workspace, ROWS)
    before = current_rows()
    ingest_rows(workspace, ROWS)
    assert current_rows() == before


def test_an_unchanged_file_is_not_downloaded_again(workspace, monkeypatch):
    zip_file = make_zip(workspace / "new.zip", ROWS)
    ingest.ingest_zip(zip_file, etag="same", min_rows=1)
    monkeypatch.setattr(ingest, "get_etag", lambda url: "same")
    monkeypatch.setattr(ingest, "download", lambda *args: pytest.fail("downloaded again"))
    ingest.main()


@pytest.mark.parametrize(
    ("rows", "release", "message"),
    [
        ([result("Test Lifter 1", Squat3Kg="heavy")], "2024-01-20-bbb222", "expected types"),
        ([result("Test Lifter 1", Date="2030-01-01")], "2024-01-20-bbb222", "after the release"),
        (ROWS, "2024-01-06-bbb222", "older than the last good one"),
        (ROWS[:1], "2024-01-20-bbb222", "Row count fell"),
    ],
)
def test_bad_release_never_replaces_the_good_one(workspace, rows, release, message):
    append_release(config.RELEASE_LOG, dict.fromkeys(FIELDS, 0) | ingest_rows(workspace, ROWS))
    before = (current_rows(), config.MANIFEST_FILE.read_text())

    with pytest.raises(ingest.BadReleaseError, match=message):
        ingest_rows(workspace, rows, release)

    assert (current_rows(), config.MANIFEST_FILE.read_text()) == before


@pytest.mark.parametrize(
    ("rows", "release", "min_rows", "message"),
    [
        ([result("Test Lifter 1", Squat3Kg="heavy")], "2024-01-20-bbb222", 1, "expected types"),
        ([result("Test Lifter 1", Date="2030-01-01")], "2024-01-20-bbb222", 1, "after the release"),
        (ROWS, "2024-01-06-bbb222", 1, "older than the last good one"),
        (ROWS, "2024-01-20-bbb222", ingest.MIN_ROWS, "Only 2 rows"),
    ],
)
def test_a_new_baseline_does_not_accept_bad_data(
    workspace, monkeypatch, rows, release, min_rows, message
):
    append_release(config.RELEASE_LOG, dict.fromkeys(FIELDS, 0) | ingest_rows(workspace, ROWS))
    monkeypatch.setenv("NEW_BASELINE", "true")
    with pytest.raises(ingest.BadReleaseError, match=message):
        ingest_rows(workspace, rows, release, min_rows)


def test_a_new_baseline_accepts_lost_rows(workspace, monkeypatch):
    append_release(config.RELEASE_LOG, dict.fromkeys(FIELDS, 0) | ingest_rows(workspace, ROWS))
    monkeypatch.setenv("NEW_BASELINE", "true")
    assert ingest_rows(workspace, ROWS[:1], "2024-01-20-bbb222")["row_count"] == 1


@pytest.mark.parametrize("new_baseline", ["false", "true"])
def test_release_date_can_be_at_most_tomorrow_utc(workspace, monkeypatch, new_baseline):
    monkeypatch.setenv("NEW_BASELINE", new_baseline)
    today = datetime.now(UTC).date()
    ingest_rows(workspace, ROWS, f"{today + timedelta(days=1)}-aaa111")
    with pytest.raises(ingest.BadReleaseError, match="more than one day"):
        ingest_rows(workspace, ROWS, f"{today + timedelta(days=2)}-bbb222")


def test_too_few_rows_are_rejected(workspace):
    with pytest.raises(ingest.BadReleaseError, match="Only 2 rows"):
        ingest_rows(workspace, ROWS, min_rows=ingest.MIN_ROWS)


def test_damaged_zip_is_rejected(workspace):
    zip_file = workspace / "broken.zip"
    zip_file.write_bytes(b"this is not a zip file")
    with pytest.raises(ingest.BadReleaseError, match="damaged"):
        ingest.ingest_zip(zip_file)


@pytest.mark.parametrize(
    ("header", "message"),
    [
        (",".join(column for column in COLUMNS if column != "Place"), "missing"),
        (",".join([*COLUMNS, "NewColumn"]), "added or moved"),
    ],
)
def test_changed_columns_are_rejected(header, message):
    with pytest.raises(ingest.BadReleaseError, match=message):
        ingest.check_header(header)


def test_error_messages_do_not_contain_names(workspace):
    rows = [result("Test Lifter 1"), result("Test Lifter 2", Squat3Kg="heavy")]
    with pytest.raises(ingest.BadReleaseError) as caught:
        ingest_rows(workspace, rows)
    # The header is line 1, so the second result is line 3.
    assert "line 3, column Squat3Kg" in str(caught.value)
    # The full traceback is what a public log would show.
    assert "Test Lifter" not in "".join(traceback.format_exception(caught.value))
