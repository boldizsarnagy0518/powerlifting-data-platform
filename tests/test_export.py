import json

import duckdb
import pytest

from pipeline import export


def write_run(
    tmp_path,
    command="build",
    model_status="success",
    test_status="pass",
    skip=None,
    not_run=None,
    manifest_run="run 1",
):
    """Write a small run_results.json and manifest.json like the ones dbt leaves behind."""
    results = [
        {"unique_id": f"model.third_attempts.{table}", "status": model_status}
        for table in export.PUBLIC_TABLES
        if table != skip
    ]
    results.append({"unique_id": "test.third_attempts.some_check.abc123", "status": test_status})
    results.append({"unique_id": "unit_test.third_attempts.some_model.jumps", "status": "pass"})
    kinds = {"model": "model", "test": "test", "unit_test": "unit_test"}
    known = {
        r["unique_id"]: {"resource_type": kinds[r["unique_id"].split(".")[0]]} for r in results
    }
    manifest = {
        "metadata": {"invocation_id": manifest_run},
        "nodes": {key: node for key, node in known.items() if node["resource_type"] != "unit_test"},
        "unit_tests": {
            k: node for k, node in known.items() if node["resource_type"] == "unit_test"
        },
    }
    (tmp_path / "manifest.json").write_text(json.dumps(manifest))

    run = {
        "metadata": {"invocation_id": "run 1"},
        "args": {"which": command},
        "results": [r for r in results if r["unique_id"] != not_run],
    }
    file = tmp_path / "run_results.json"
    file.write_text(json.dumps(run))
    return file


def test_a_green_build_gives_the_list_of_checks(tmp_path):
    assert export.read_dbt_results(write_run(tmp_path)) == [
        {"test_name": "some_check", "test_type": "data test", "status": "pass"},
        {"test_name": "some_model", "test_type": "unit test", "status": "pass"},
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
        # Everything in the results is green, but the project has a test that is not among them.
        ({"not_run": "test.third_attempts.some_check.abc123"}, "did not run.*some_check"),
        ({"not_run": "unit_test.third_attempts.some_model.jumps"}, "did not run.*jumps"),
        ({"manifest_run": "run 2"}, "another dbt command"),
    ],
)
@pytest.mark.parametrize("new_baseline", ["false", "true"])
def test_anything_else_is_refused(tmp_path, monkeypatch, changes, message, new_baseline):
    monkeypatch.setenv("NEW_BASELINE", new_baseline)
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
