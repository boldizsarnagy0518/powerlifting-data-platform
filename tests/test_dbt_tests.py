"""Breaks finished tables on purpose and checks that the right dbt tests notice it."""

import json

import duckdb

from pipeline import config
from pipeline.export import PUBLIC_TABLES
from tests.conftest import result

ROWS = [
    result("Test Lifter 1"),
    result("Test Lifter 2", Squat2Kg=""),
    # Bench press only. This one gets squats below.
    result("Test Lifter 3", Event="B", Squat1Kg="", Squat2Kg="", Squat3Kg="", Best3SquatKg=""),
]


def change_warehouse(*statements: str) -> None:
    with duckdb.connect(str(config.WAREHOUSE_FILE)) as connection:
        for statement in statements:
            connection.execute(statement)


def failed_tests() -> set[str]:
    run = json.loads(config.DBT_RESULTS_FILE.read_text(encoding="utf-8"))
    return {r["unique_id"].split(".")[2] for r in run["results"] if r["status"] != "pass"}


def test_missing_sex_and_equipment_stop_the_build(run_pipeline):
    rows = [result("A", Sex="", Equipment=""), result("B", Squat3Kg="-200", Best3SquatKg="190")]
    assert not run_pipeline(rows, "2024-01-13-aaa111")
    failed = failed_tests()
    assert "not_null_stg_opl__results_sex" in failed
    assert "not_null_stg_opl__results_equipment" in failed


def test_broken_tables_are_noticed(run_pipeline, run_dbt):
    assert run_pipeline(ROWS, "2024-01-13-aaa111")

    # A usable lift that gets lost after the exclusions were counted
    change_warehouse("delete from int_third_attempts where result_id = 1")
    assert not run_dbt("test")
    assert failed_tests() == {"assert_no_lift_is_lost"}

    # Empty tables pass every test that looks for bad rows.
    change_warehouse(*(f"delete from {table}" for table in PUBLIC_TABLES))
    # A squat at a bench press meet
    changed_file = config.RESULTS_FILE.with_name("changed.parquet")
    duckdb.execute(
        f"""
        copy (
            select * replace (if(Name = 'Test Lifter 3', 200, Best3SquatKg) as Best3SquatKg)
            from '{config.RESULTS_FILE.as_posix()}'
        ) to '{changed_file.as_posix()}' (format parquet)
        """
    )
    changed_file.replace(config.RESULTS_FILE)
    assert not run_dbt("test")
    assert failed_tests() == {
        "assert_no_lift_is_lost",
        "lifts_match_the_event",
        *(f"is_not_empty_{table}_" for table in PUBLIC_TABLES),
    }
