"""Runs the pipeline on invented results and checks what ends up in the marts."""

import duckdb
import pytest

from pipeline import config, export, release_check
from pipeline.release_check import SuspiciousChangeError
from tests.conftest import result


def fetch(query: str) -> list[tuple]:
    with duckdb.connect(str(config.WAREHOUSE_FILE), read_only=True) as connection:
        return connection.execute(query).fetchall()


def test_zero_weight_attempts_are_left_out_and_counted(run_pipeline, monkeypatch):
    rows = [
        result("Test Lifter 1"),
        # Without the rule, a second attempt of 0 kg would be a miss with a jump of 200 kg.
        result("Test Lifter 2", Squat2Kg="0"),
        result("Test Lifter 3", Squat1Kg="0"),
        # No other weight is known here, but the lift still has to be counted.
        result("Test Lifter 4", Squat1Kg="", Squat2Kg="", Squat3Kg="0", Best3SquatKg=""),
    ]
    assert run_pipeline(rows, "2024-01-13-aaa111")
    assert sorted(fetch("select lift, status, lifts from mart_exclusions")) == [
        ("squat", "usable", 1),
        ("squat", "zero-weight attempt", 3),
    ]
    assert fetch("select sum(attempts) from mart_third_attempt_success where sex = 'All'") == [(2,)]

    # Too many of them stop the release, even when somebody asked for a new baseline.
    monkeypatch.setattr(release_check, "MAX_DATA_ERRORS", 2)
    monkeypatch.setenv("NEW_BASELINE", "true")
    with pytest.raises(SuspiciousChangeError, match="3 lifts with 'zero-weight attempt'"):
        export.main()
    assert not config.SITE_DATA_DIR.exists()


def test_duplicates_do_not_depend_on_the_order_of_the_file(run_pipeline):
    rows = [
        # The same lifts in a more supportive category: they count as raw.
        result("Test Lifter 1", Equipment="Multi-ply"),
        result("Test Lifter 1", Equipment="Raw"),
        result("Test Lifter 2", Equipment="Unlimited"),
        result("Test Lifter 2", Equipment="Single-ply"),
        # Only one of the two listings may be used, so that one counts.
        result("Test Lifter 3", Place="DD"),
        result("Test Lifter 3"),
        result("Test Lifter 4", Sanctioned="No"),
        result("Test Lifter 4"),
        # Two bodyweights would mean two weight classes.
        result("Test Lifter 5", BodyweightKg="83.5"),
        result("Test Lifter 5", BodyweightKg="82.5"),
        result("Test Lifter 5", BodyweightKg=""),
    ]
    tables = ["mart_third_attempt_success", "mart_exclusions", "mart_group_sizes"]
    results = []
    for order, release in ((rows, "2024-01-13-aaa111"), (rows[::-1], "2024-01-20-bbb222")):
        assert run_pipeline(order, release)
        results.append([sorted(fetch(f"select * from {table}")) for table in tables])
    assert results[0] == results[1]

    by_group = "select equipment, weight_class, attempts from mart_third_attempt_success "
    assert sorted(fetch(by_group + "where equipment != 'All' and weight_class != 'All'")) == [
        ("Raw", "83", 4),
        ("Single-ply", "83", 1),
    ]
    assert sorted(fetch("select status, lifts from mart_exclusions")) == [
        ("doping disqualification", 1),
        ("same lifts listed twice", 4),
        ("unsanctioned meet", 1),
        ("usable", 5),
    ]
