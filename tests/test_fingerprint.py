import hmac

import duckdb
import pytest

from pipeline import config, fingerprint, ingest
from tests.conftest import TEST_KEY, make_zip, result


@pytest.mark.parametrize("text", ["", "Test Lifter 1|2024-01-06", "Teszt Őrs|Győr", "x" * 500])
def test_sql_hash_is_the_same_as_python_hmac(text):
    key = TEST_KEY.encode()
    in_sql = duckdb.execute(
        f"select {fingerprint.keyed_hash_sql('$text')}", {"text": text} | fingerprint.key_pads(key)
    ).fetchone()[0]
    in_python = int.from_bytes(hmac.digest(key, text.encode(), "sha256")[:8])
    assert in_sql == in_python


def test_fingerprint_file_has_only_numbers_and_the_release(workspace):
    ingest.ingest_zip(make_zip(workspace / "new.zip", [result("Test Lifter 1")]), min_rows=1)
    fingerprint.main()
    file = config.FINGERPRINT_DIR / "2024-01-13-aaa111.parquet"
    columns = duckdb.execute(f"describe from '{file.as_posix()}'").fetchall()
    assert [(name, kind) for name, kind, *_ in columns] == [
        ("release_id", "VARCHAR"),
        ("result_key", "UBIGINT"),
        ("content_hash", "UBIGINT"),
    ]
    assert b"Test Lifter" not in file.read_bytes()


def test_another_key_is_refused(workspace, monkeypatch):
    ingest.ingest_zip(make_zip(workspace / "new.zip", [result("Test Lifter 1")]), min_rows=1)
    fingerprint.main()
    monkeypatch.setenv("FINGERPRINT_KEY", "another-key-that-is-long-enough-to-be-used")
    with pytest.raises(SystemExit, match="differs from the key used before"):
        fingerprint.main()


def test_a_missing_key_is_refused(workspace, monkeypatch):
    monkeypatch.delenv("FINGERPRINT_KEY")
    with pytest.raises(SystemExit, match="Set FINGERPRINT_KEY"):
        fingerprint.main()
