"""Runs the pipeline on invented results and checks what ends up in the marts."""

import duckdb

from pipeline import config
from tests.conftest import result


def fetch(query: str) -> list[tuple]:
    with duckdb.connect(str(config.WAREHOUSE_FILE), read_only=True) as connection:
        return connection.execute(query).fetchall()


def test_zero_weight_attempts_are_left_out_and_counted(run_pipeline):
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
