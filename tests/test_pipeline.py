"""Runs all steps on two invented releases, to test the release comparison from end to end."""

import duckdb
import pytest

from pipeline import config, export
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


def test_two_releases(run_pipeline):
    build = run_pipeline(FIRST_RELEASE, "2024-01-13-aaa111")
    assert build.returncode == 0, build.stdout
    # Nothing to compare with yet, so the counts must be empty and not zero.
    assert fetch(COMPARISON) == [(None, None, None, None, None, 2)]
    export.main()
    assert len(list(config.SITE_DATA_DIR.glob("*.parquet"))) == len(export.PUBLIC_TABLES) + 1

    build = run_pipeline(SECOND_RELEASE, "2024-01-20-bbb222")
    assert build.returncode == 0, build.stdout
    assert fetch(COMPARISON) == [("2024-01-13-aaa111", 2, 2, 2, 2, 2)]
    export.main()
    assert [row["release_id"] for row in read_log(config.RELEASE_LOG)] == [
        "2024-01-13-aaa111",
        "2024-01-20-bbb222",
    ]


def test_a_failed_check_keeps_the_last_good_export(run_pipeline):
    run_pipeline(FIRST_RELEASE, "2024-01-13-aaa111")
    export.main()
    before = {file.name: file.read_bytes() for file in config.SITE_DATA_DIR.iterdir()}

    # An equipment value that nobody has seen before passes the file checks, but not dbt.
    build = run_pipeline(
        [*SECOND_RELEASE, result("Test Lifter 7", Equipment="Exoskeleton")], "2024-01-20-bbb222"
    )
    assert build.returncode != 0
    with pytest.raises(export.ExportError, match="did not pass"):
        export.main()

    assert {file.name: file.read_bytes() for file in config.SITE_DATA_DIR.iterdir()} == before
    assert len(read_log(config.RELEASE_LOG)) == 1
