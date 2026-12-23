"""Step 4: write the data for the public page, but only if every dbt check passed.

Run with: uv run python -m pipeline.export

The page reads only the files written here. If this step stops, the files from the last
good release stay in place.
"""

import json
import shutil
from pathlib import Path

import duckdb

from pipeline import config, release_check, site_data
from pipeline.release_log import append_release, read_log

# The public files are made from these tables only. None of them has a lifter name.
PUBLIC_TABLES = [
    "mart_third_attempt_success",
    "mart_group_sizes",
    "mart_exclusions",
    "mart_attempt_coverage",
    "mart_missing_values",
    "mart_release_comparison",
]


class ExportError(Exception):
    """The data must not be published."""


def read_dbt_results(results_file: Path) -> list[dict]:
    """Return one row per dbt test. Stop if the last build was incomplete or not all green."""
    run = json.loads(results_file.read_text(encoding="utf-8"))
    # dbt writes the manifest next to the results. It lists every model and test of the project.
    manifest_file = results_file.with_name("manifest.json")
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    if run["args"]["which"] != "build":
        raise ExportError("The last dbt command was not 'dbt build'")
    if run["metadata"]["invocation_id"] != manifest["metadata"]["invocation_id"]:
        raise ExportError("The manifest is from another dbt command, run dbt build again")

    # unique_id looks like "model.third_attempts.mart_exclusions"
    results = [
        {
            "kind": result["unique_id"].split(".")[0],
            "name": result["unique_id"].split(".")[2],
            "status": result["status"],
        }
        for result in run["results"]
    ]

    not_green = [r["name"] for r in results if r["status"] not in ("success", "pass")]
    if not_green:
        raise ExportError(f"dbt steps that did not pass: {not_green}")

    built = {r["name"] for r in results if r["kind"] == "model"}
    not_built = [table for table in PUBLIC_TABLES if table not in built]
    if not_built:
        raise ExportError(f"Not built in the last dbt run: {not_built}")

    # A build with --select or --exclude is green too, but it did not check everything.
    expected = manifest["nodes"].keys() | manifest["unit_tests"].keys()
    not_run = sorted(expected - {result["unique_id"] for result in run["results"]})
    if not_run:
        raise ExportError(f"Models or tests that did not run: {not_run}")

    test_kinds = {"test": "data test", "unit_test": "unit test"}
    return [
        {"test_name": r["name"], "test_type": test_kinds[r["kind"]], "status": r["status"]}
        for r in results
        if r["kind"] in test_kinds
    ]


def texts(value) -> set[str]:
    """Collect every text in a JSON value. Keys such as "squat|M|93" also give their parts."""
    if isinstance(value, str):
        return {value, *value.split("|")}
    if isinstance(value, dict):
        return set().union(*(texts(key) | texts(item) for key, item in value.items()))
    if isinstance(value, list):
        return set().union(*(texts(item) for item in value))
    return set()


def check_no_names(connection: duckdb.DuckDBPyConnection, folder: Path) -> None:
    """Compare every text in the public files with the list of lifter names."""
    for file in folder.iterdir():
        public_texts = sorted(texts(json.loads(file.read_text(encoding="utf-8"))))
        leaks = connection.execute(
            "select count(*) from stg_opl__results where lifter_name in (select unnest(?))",
            [public_texts],
        ).fetchone()[0]
        if leaks:
            # Do not print the name: this message ends up in a public log.
            raise ExportError(f"{file.name} has lifter names")


def main() -> None:
    tests = read_dbt_results(config.DBT_RESULTS_FILE)
    manifest = json.loads(config.MANIFEST_FILE.read_text(encoding="utf-8"))

    new_files = config.DATA_DIR / "export"
    shutil.rmtree(new_files, ignore_errors=True)
    new_files.mkdir()

    with duckdb.connect(str(config.WAREHOUSE_FILE), read_only=True) as connection:
        built_release = connection.execute(
            "select release_id from mart_release_comparison"
        ).fetchone()[0]
        if built_release != manifest["release_id"]:
            raise ExportError(f"The warehouse holds {built_release}, run dbt build again")

        numbers = release_check.measure(connection, manifest["row_count"])
        release_check.check_data_errors(numbers)
        log = read_log(config.RELEASE_LOG)
        if release_check.is_new_baseline():
            print("NEW_BASELINE is set, so the release is not compared with the last one.")
        elif log:
            release_check.compare(numbers, log[-1])

        files = {
            "third-attempts.json": site_data.third_attempts(connection),
            "data-quality.json": site_data.data_quality(connection, tests),
            "releases.json": site_data.releases(connection),
        }
        for name, content in files.items():
            text = json.dumps(content, ensure_ascii=False, separators=(",", ":"))
            (new_files / name).write_text(text, encoding="utf-8")
        check_no_names(connection, new_files)

    # Everything is ready: replace the files of the last good release.
    config.SITE_DATA_DIR.mkdir(parents=True, exist_ok=True)
    for name in files:
        (new_files / name).replace(config.SITE_DATA_DIR / name)
    shutil.rmtree(new_files)

    append_release(config.RELEASE_LOG, manifest | numbers)
    print(f"Exported {len(files)} files, {len(tests)} dbt tests passed.")


if __name__ == "__main__":
    main()
