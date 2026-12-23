import json

import duckdb
import pytest

from pipeline import export


def write_run(tmp_path, command="build", model_status="success", test_status="pass", skip=None):
    """Write a small run_results.json like the one dbt leaves behind."""
    results = [
        {"unique_id": f"model.third_attempts.{table}", "status": model_status}
        for table in export.PUBLIC_TABLES
        if table != skip
    ]
    results.append({"unique_id": "test.third_attempts.some_check.abc123", "status": test_status})
    file = tmp_path / "run_results.json"
    file.write_text(json.dumps({"args": {"which": command}, "results": results}))
    return file


def test_a_green_build_gives_the_list_of_checks(tmp_path):
    assert export.read_dbt_results(write_run(tmp_path)) == [
        {"test_name": "some_check", "test_type": "data test", "status": "pass"}
    ]


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"test_status": "fail"}, "some_check"),
        ({"test_status": "warn"}, "some_check"),
        ({"model_status": "error"}, "did not pass"),
        ({"model_status": "skipped"}, "did not pass"),
        ({"command": "test"}, "not 'dbt build'"),
        ({"skip": "mart_exclusions"}, "Not built.*mart_exclusions"),
    ],
)
def test_anything_else_is_refused(tmp_path, changes, message):
    with pytest.raises(export.ExportError, match=message):
        export.read_dbt_results(write_run(tmp_path, **changes))


@pytest.mark.parametrize(
    "content",
    [
        {"rows": [{"label": "Test Lifter 1"}]},
        {"groups": {"squat|Test Lifter 1": 3}},
        [["n", ["Test Lifter 1"]]],
    ],
)
def test_a_lifter_name_in_a_public_file_is_found(tmp_path, content):
    file = tmp_path / "leak.json"
    file.write_text(json.dumps(content))
    with duckdb.connect() as connection:
        connection.execute("create table stg_opl__results as select 'Test Lifter 1' as lifter_name")
        with pytest.raises(export.ExportError, match="leak.json has lifter names"):
            export.check_no_names(connection, tmp_path)

        file.write_text(json.dumps({"label": "squat", "attempts": 3}))
        export.check_no_names(connection, tmp_path)
