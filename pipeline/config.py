"""Paths and constants shared by the pipeline steps."""

import os
from pathlib import Path

SOURCE_URL = "https://openpowerlifting.gitlab.io/opl-csv/files/openpowerlifting-latest.zip"

# Everything in DATA_DIR is local only and ignored by Git.
DATA_DIR = Path(os.environ.get("OPL_DATA_DIR", "data"))
RAW_DIR = DATA_DIR / "raw"
CURRENT_DIR = DATA_DIR / "current"
RESULTS_FILE = CURRENT_DIR / "results.parquet"
MANIFEST_FILE = CURRENT_DIR / "manifest.json"
FINGERPRINT_DIR = DATA_DIR / "fingerprints"
WAREHOUSE_FILE = DATA_DIR / "warehouse.duckdb"

# Public outputs. These contain no lifter names.
RELEASE_LOG = Path(os.environ.get("OPL_RELEASE_LOG", "release_log.csv"))
SITE_DATA_DIR = Path(os.environ.get("OPL_SITE_DATA_DIR", "site/data"))

# Written by dbt after every command.
DBT_RESULTS_FILE = Path("transform/target/run_results.json")
