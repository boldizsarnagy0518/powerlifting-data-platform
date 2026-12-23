"""Follow 10 random results from the raw CSV line to their group in the final table.

Run with: uv run python -m checks.trace_results [seed]

Each line is read with Python's csv module and judged with plain Python, then compared with
the warehouse. No lifter names are printed.
"""

import csv
import io
import json
import random
import sys
import zipfile
from decimal import Decimal

import duckdb

from pipeline import config

SAMPLE_SIZE = 10
CLASS_LIMITS = {
    "M": [59, 66, 74, 83, 93, 105, 120],
    "F": [47, 52, 57, 63, 69, 76, 84],
}
MADE_BINS = [
    (Decimal("2.5"), "up to 2.5 kg"),
    (Decimal("5"), ">2.5 to 5 kg"),
    (Decimal("7.5"), ">5 to 7.5 kg"),
    (Decimal("10"), ">7.5 to 10 kg"),
    (Decimal("15"), ">10 to 15 kg"),
]


def read_lines(numbers: set[int]) -> dict[int, dict]:
    """Read the chosen data lines from the raw CSV. Line 1 comes right after the header."""
    release_id = json.loads(config.MANIFEST_FILE.read_text(encoding="utf-8"))["release_id"]
    with zipfile.ZipFile(config.RAW_DIR / f"{release_id}.zip") as archive:
        name = next(name for name in archive.namelist() if name.endswith(".csv"))
        with archive.open(name) as file:
            text = io.TextIOWrapper(file, encoding="utf-8", newline="")
            header = next(text)
            last = max(numbers)
            chosen = {}
            for number, line in enumerate(text, start=1):
                if number in numbers:
                    chosen[number] = next(csv.DictReader([header, line], quoting=csv.QUOTE_NONE))
                if number == last:
                    return chosen
    raise SystemExit("The raw file is shorter than the Parquet file.")


def expected_group(row: dict, lift: str) -> tuple | None:
    """What should the final table say about this lift? None means it should not be used."""
    second_text, third_text = row[f"{lift}2Kg"], row[f"{lift}3Kg"]
    if not second_text or not third_text:
        return None
    second, third = Decimal(second_text), Decimal(third_text)
    if second == 0 or third == 0:
        return None
    jump = abs(third) - abs(second)

    limits = CLASS_LIMITS.get(row["Sex"])
    if limits and row["BodyweightKg"]:
        bodyweight = Decimal(row["BodyweightKg"])
        weight_class = next((str(top) for top in limits if bodyweight <= top), f"{limits[-1]}+")
    else:
        weight_class = "Unknown"

    if second > 0:
        jump_bin = next((label for top, label in MADE_BINS if jump <= top), "over 15 kg")
    elif jump == 0:
        jump_bin = "same weight"
    else:
        jump_bin = "up to 5 kg more" if jump <= 5 else "over 5 kg more"

    equipment = row["Equipment"] if row["Equipment"] not in ("Unlimited", "Straps") else "Other"
    result = "made" if second > 0 else "missed"
    return (weight_class, equipment, result, jump, jump_bin, third > 0)


def main() -> None:
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 20261219
    problems = 0
    with duckdb.connect(str(config.WAREHOUSE_FILE), read_only=True) as connection:
        # Results with at least one usable lift, so that every trace reaches the final table.
        usable = connection.execute(
            "select distinct result_id from int_third_attempts order by result_id"
        ).fetchall()
        numbers = {row[0] for row in random.Random(seed).sample(usable, SAMPLE_SIZE)}
        lines = read_lines(numbers)

        for number in sorted(numbers):
            row = lines[number]
            print(f"\nLine {number}: {row['Federation']} {row['Date']}, {row['Event']}")
            for lift in ("Squat", "Bench", "Deadlift"):
                attempts = " / ".join(row[f"{lift}{n}Kg"] or "-" for n in (1, 2, 3))
                found = connection.execute(
                    """
                    select weight_class, equipment, second_attempt, jump_kg, jump_bin, is_success
                    from int_third_attempts where result_id = ? and lift = ?
                    """,
                    [number, lift.lower()],
                ).fetchone()
                reason = connection.execute(
                    "select exclusion_reason from int_attempt_checks "
                    "where result_id = ? and lift = ?",
                    [number, lift.lower()],
                ).fetchone()

                if found is None:
                    # Fine when an attempt is missing, or when dbt gives a reason to check by eye.
                    print(f"  {lift:8} {attempts}: not used ({reason[0] if reason else 'no lift'})")
                    if reason is None and expected_group(row, lift) is not None:
                        problems += 1
                    continue

                same = found == expected_group(row, lift)
                weight_class, equipment, second, jump, jump_bin, success = found
                group_id = (
                    f"{lift.lower()} | {row['Sex']} | {weight_class} | {equipment} | "
                    f"{second} | {jump_bin}"
                )
                group = connection.execute(
                    "select attempts, success_rate from mart_third_attempt_success "
                    "where group_id = ?",
                    [group_id],
                ).fetchone()
                shown = f"n={group[0]:,}, {group[1]:.1%}" if group else "hidden, too small"
                problems += not same
                print(
                    f"  {lift:8} {attempts}: jump {jump}, {'good' if success else 'no'} lift "
                    f"-> [{group_id}] ({shown}) {'OK' if same else 'DIFFERENT'}"
                )
    print(f"\n{SAMPLE_SIZE} results traced, {problems} problems.")
    if problems:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
