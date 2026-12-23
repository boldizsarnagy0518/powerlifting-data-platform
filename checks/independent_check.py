"""Recalculate three groups from the raw zip with Polars and compare them with the dbt result.

Run with: uv run python -m checks.independent_check

This code shares nothing with the dbt models: another engine, another input (the raw CSV and
not the Parquet file), and the rules written again from docs/DOMAIN_RULES.md.
"""

import io
import json
import zipfile

import duckdb
import polars as pl

from pipeline import config

# From least to most supportive. When the same lifts are listed twice, the first one counts.
SUPPORT = {"Raw": 1, "Wraps": 2, "Single-ply": 3, "Multi-ply": 4}
LISTED_ONCE = ["Name", "Date", "Federation", "MeetCountry", "MeetState", "MeetTown", "MeetName"]

GROUPS = [
    {
        "title": "Men, 93 kg, raw squat, made second, more than 5 and up to 7.5 kg added",
        "id": "squat | M | 93 | Raw | made | >5 to 7.5 kg",
        "lift": "Squat",
        "filter": (pl.col("Sex") == "M")
        & (pl.col("BodyweightKg") > 83)
        & (pl.col("BodyweightKg") <= 93)
        & (pl.col("Equipment") == "Raw")
        & (pl.col("second") > 0)
        & (pl.col("jump") > 5)
        & (pl.col("jump") <= 7.5),
    },
    {
        "title": "Women, 63 kg, raw bench press, made second, up to 2.5 kg added",
        "id": "bench | F | 63 | Raw | made | up to 2.5 kg",
        "lift": "Bench",
        "filter": (pl.col("Sex") == "F")
        & (pl.col("BodyweightKg") > 57)
        & (pl.col("BodyweightKg") <= 63)
        & (pl.col("Equipment") == "Raw")
        & (pl.col("second") > 0)
        & (pl.col("jump") > 0)
        & (pl.col("jump") <= 2.5),
    },
    {
        "title": "Everybody, deadlift, missed second, same weight again",
        "id": "deadlift | All | All | All | missed | same weight",
        "lift": "Deadlift",
        "filter": (pl.col("second") < 0) & (pl.col("jump") == 0),
    },
]


def read_raw_csv() -> pl.DataFrame:
    release_id = json.loads(config.MANIFEST_FILE.read_text(encoding="utf-8"))["release_id"]
    with zipfile.ZipFile(config.RAW_DIR / f"{release_id}.zip") as archive:
        name = next(name for name in archive.namelist() if name.endswith(".csv"))
        content = io.BytesIO(archive.read(name))
    attempts = [f"{lift}{n}Kg" for lift in ("Squat", "Bench", "Deadlift") for n in (1, 2, 3)]
    columns = [*LISTED_ONCE, "Sex", "Equipment", "BodyweightKg", "Place", "Sanctioned", *attempts]
    raw = pl.read_csv(content, columns=columns, infer_schema=False, quote_char=None)
    return raw.with_columns(
        # Two decimals at most, so whole hundredths avoid any rounding error.
        pl.col("BodyweightKg", *attempts).cast(pl.Decimal(7, 2), strict=True)
    )


def success_of_group(raw: pl.DataFrame, group: dict) -> tuple[int, int]:
    first, second, third = (f"{group['lift']}{n}Kg" for n in (1, 2, 3))
    pairs = (
        raw.filter(pl.col(second).is_not_null(), pl.col(third).is_not_null())
        # An unknown first attempt is fine, a zero is not.
        .filter(pl.all_horizontal((pl.col(first, second, third) != 0).fill_null(True)))
        .filter(pl.col("Place") != "DD", pl.col("Sanctioned") != "No")
        # Lifts listed for a second division happened only once.
        .with_columns(support=pl.col("Equipment").replace_strict(SUPPORT, default=5))
        .sort("support", "Equipment", "BodyweightKg", nulls_last=True)
        .unique(subset=[*LISTED_ONCE, first, second, third], keep="first", maintain_order=True)
        .with_columns(second=pl.col(second), jump=pl.col(third).abs() - pl.col(second).abs())
        .filter(group["filter"])
    )
    return pairs.height, pairs.filter(pl.col(third) > 0).height


def main() -> None:
    raw = read_raw_csv()
    print(f"Raw rows read with Polars: {raw.height:,}")
    failed = False
    with duckdb.connect(str(config.WAREHOUSE_FILE), read_only=True) as connection:
        for group in GROUPS:
            polars_result = success_of_group(raw, group)
            dbt_result = connection.execute(
                "select attempts, successes from mart_third_attempt_success where group_id = ?",
                [group["id"]],
            ).fetchone()
            same = polars_result == dbt_result
            failed = failed or not same
            attempts, successes = polars_result
            print(f"\n{group['title']}")
            print(f"  Polars: {successes:,} of {attempts:,} = {successes / attempts:.4%}")
            print(f"  dbt:    {dbt_result[1]:,} of {dbt_result[0]:,}")
            print(f"  {'SAME' if same else 'DIFFERENT'}")
    if failed:
        raise SystemExit("The independent result differs from dbt.")


if __name__ == "__main__":
    main()
