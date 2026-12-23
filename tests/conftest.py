"""Shared fixtures. Every lifter, meet and result in the tests is invented."""

import json
import zipfile
from pathlib import Path

import pytest

from pipeline import config, fingerprint, ingest
from pipeline.schema import COLUMNS

TEST_KEY = "test-key-that-is-not-a-real-secret-1234"


def result(name: str, **values) -> dict:
    """One CSV row with sensible defaults. Keyword arguments replace single columns."""
    row = dict.fromkeys(COLUMNS, "")
    row |= {
        "Name": name,
        "Sex": "M",
        "Event": "SBD",
        "Equipment": "Raw",
        "Division": "Open",
        "BodyweightKg": "82.5",
        "WeightClassKg": "83",
        "Squat1Kg": "180",
        "Squat2Kg": "190",
        "Squat3Kg": "200",
        "Best3SquatKg": "200",
        "TotalKg": "500",
        "Place": "1",
        "Federation": "TestFed",
        "Date": "2024-01-06",
        "MeetCountry": "Hungary",
        "MeetName": "Test Open",
        "Sanctioned": "Yes",
    }
    return row | values


def make_zip(path: Path, rows: list[dict], release: str = "2024-01-13-aaa111") -> Path:
    """Build a zip with the same layout as the real download."""
    lines = [",".join(COLUMNS)] + [",".join(row.values()) for row in rows]
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        folder = f"openpowerlifting-{release[:10]}"
        archive.writestr(f"{folder}/openpowerlifting-{release}.csv", "\n".join(lines) + "\n")
        archive.writestr(f"{folder}/LICENSE.txt", "public domain")
    return path


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    """Point every pipeline path to an empty temporary folder."""
    data = tmp_path / "data"
    monkeypatch.setattr(config, "DATA_DIR", data)
    monkeypatch.setattr(config, "RAW_DIR", data / "raw")
    monkeypatch.setattr(config, "CURRENT_DIR", data / "current")
    monkeypatch.setattr(config, "RESULTS_FILE", data / "current" / "results.parquet")
    monkeypatch.setattr(config, "MANIFEST_FILE", data / "current" / "manifest.json")
    monkeypatch.setattr(config, "FINGERPRINT_DIR", data / "fingerprints")
    monkeypatch.setattr(config, "WAREHOUSE_FILE", data / "warehouse.duckdb")
    monkeypatch.setattr(config, "RELEASE_LOG", tmp_path / "release_log.csv")
    monkeypatch.setattr(config, "SITE_DATA_DIR", tmp_path / "site_data")
    monkeypatch.setenv("OPL_DATA_DIR", data.as_posix())
    monkeypatch.setenv("FINGERPRINT_KEY", TEST_KEY)
    monkeypatch.delenv("NEW_BASELINE", raising=False)
    return tmp_path


@pytest.fixture
def run_dbt(workspace, monkeypatch):
    """Return a function that runs a dbt command, such as build, on the temporary folder.

    It returns True when the command succeeded.
    """
    # Importing dbt takes several seconds, so only the end-to-end tests pay for it.
    from dbt.adapters.duckdb.connections import DuckDBConnectionManager
    from dbt.cli.main import dbtRunner

    target_dir = workspace / "dbt_target"
    monkeypatch.setattr(config, "DBT_RESULTS_FILE", target_dir / "run_results.json")

    def run(command: str) -> bool:
        arguments = [
            command,
            *("--project-dir", "transform", "--profiles-dir", "transform"),
            *("--target-path", str(target_dir), "--log-path", str(workspace / "logs")),
            # The fixtures are far too small for the rules about the full data.
            *("--vars", json.dumps({"min_group_size": 1, "full_data": False})),
        ]
        succeeded = dbtRunner().invoke(arguments).success
        # dbt keeps the database file open, which would block the next step.
        DuckDBConnectionManager.close_all_connections()
        return succeeded

    return run


@pytest.fixture
def run_pipeline(workspace, run_dbt):
    """Return a function that runs all steps on a small invented release.

    It returns True when the dbt build succeeded.
    """

    def run(rows: list[dict], release: str) -> bool:
        zip_file = make_zip(workspace / "download.zip", rows, release)
        ingest.ingest_zip(zip_file, min_rows=1)
        fingerprint.main()
        return run_dbt("build")

    return run
