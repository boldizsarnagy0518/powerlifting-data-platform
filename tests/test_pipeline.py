"""Runs all steps on two invented releases, from the zip file to the page in a browser."""

import json

import duckdb
import pytest

from checks.page_check import compare_page_with_marts
from pipeline import config, export
from pipeline.release_check import SuspiciousChangeError
from pipeline.release_log import read_log
from tests.conftest import result

UNCHANGED = result("Test Lifter 1")
FIRST_RELEASE = [
    UNCHANGED,
    result("Test Lifter 2", Squat3Kg="-200", Best3SquatKg="190"),
    result("Test Lifter 3"),
    result("Test Lifter 4"),
    # Two rows that share their key, because the lifter is listed twice in one division.
    result("Test Lifter 5", Place="4"),
    result("Test Lifter 5", Place="5"),
]
SECOND_RELEASE = [
    UNCHANGED,
    # Changed: the judges' decision on the third squat was corrected.
    result("Test Lifter 2", Squat3Kg="200", Best3SquatKg="200"),
    # Removed: lifter 3. Renamed, which looks like one removed and one added: lifter 4.
    result("Test Lifter 4 #1"),
    # Changed: one of the two rows with the same key.
    result("Test Lifter 5", Place="4"),
    result("Test Lifter 5", Place="6"),
    # Added
    result("Test Lifter 6"),
]


def fetch(query: str) -> list[tuple]:
    with duckdb.connect(str(config.WAREHOUSE_FILE), read_only=True) as connection:
        return connection.execute(query).fetchall()


COMPARISON = """
    select previous_release_id, unchanged, changed, added, removed, results_sharing_a_key
    from mart_release_comparison
"""


def public_files() -> dict[str, bytes]:
    return {file.name: file.read_bytes() for file in config.SITE_DATA_DIR.iterdir()}


def test_two_releases(run_pipeline, monkeypatch):
    assert run_pipeline(FIRST_RELEASE, "2024-01-13-aaa111")
    # Nothing to compare with yet, so the counts must be empty and not zero.
    assert fetch(COMPARISON) == [(None, None, None, None, None, 2)]
    export.main()
    assert set(public_files()) == {"data-quality.json", "third-attempts.json"}
    first = json.loads(public_files()["data-quality.json"])["release"]
    assert first["release_id"] == "2024-01-13-aaa111"

    # A second revision on the same day. Its hash sorts before the first one, so only the order in
    # the release log says which one is older.
    assert run_pipeline(SECOND_RELEASE, "2024-01-13-000222")
    assert fetch(COMPARISON) == [("2024-01-13-aaa111", 2, 2, 2, 2, 2)]
    # One corrected decision moves the rate of five lifts a lot, so the release stops until
    # somebody accepts it.
    before = public_files()
    with pytest.raises(SuspiciousChangeError, match="squat_made_rate went from 80.00% to 100.00%"):
        export.main()
    assert public_files() == before
    assert len(read_log(config.RELEASE_LOG)) == 1
    monkeypatch.setenv("NEW_BASELINE", "true")
    export.main()
    assert [row["release_id"] for row in read_log(config.RELEASE_LOG)] == [
        "2024-01-13-aaa111",
        "2024-01-13-000222",
    ]
    # Even if the old standalone file is still available, the page must ignore it.
    (config.SITE_DATA_DIR / "releases.json").write_text(json.dumps(first), encoding="utf-8")
    assert compare_page_with_marts().differences == []

    # The comparison is only worth something if it notices a wrong number.
    file = config.SITE_DATA_DIR / "third-attempts.json"
    data = json.loads(file.read_text(encoding="utf-8"))
    data["groups"]["squat|M|83|Raw|made"][">7.5 to 10 kg"][1] -= 1
    file.write_text(json.dumps(data), encoding="utf-8")
    file = config.SITE_DATA_DIR / "data-quality.json"
    data = json.loads(file.read_text(encoding="utf-8"))
    federation, years = next(iter(data["coverage"].items()))
    years[0][1] += 1
    file.write_text(json.dumps(data), encoding="utf-8")
    differences = compare_page_with_marts().differences
    assert any("squat, M, 83, Raw, made, >7.5 to 10 kg" in text for text in differences)
    assert any(f"Years of {federation}, {years[0][0]}: lifts" in text for text in differences)


def test_a_failed_check_keeps_the_last_good_export(run_pipeline, monkeypatch):
    assert run_pipeline(FIRST_RELEASE, "2024-01-13-aaa111")
    export.main()
    # The page of a first release has nothing to compare with, and has to say so.
    assert compare_page_with_marts().differences == []
    before = public_files()

    # An equipment value that nobody has seen before passes the file checks, but not dbt.
    bad_release = [*SECOND_RELEASE, result("Test Lifter 7", Equipment="Exoskeleton")]
    assert not run_pipeline(bad_release, "2024-01-20-bbb222")
    for new_baseline in ("false", "true"):
        monkeypatch.setenv("NEW_BASELINE", new_baseline)
        with pytest.raises(export.ExportError, match="did not pass"):
            export.main()

    assert public_files() == before
    assert len(read_log(config.RELEASE_LOG)) == 1
