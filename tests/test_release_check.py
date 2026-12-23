import re

import pytest

from pipeline import config, release_check
from pipeline.release_check import SuspiciousChangeError, check_data_errors, compare

# What a line of release_log.csv says. The values are close to the real ones of December 2026.
SAME = {
    "row_count": 4_100_000,
    "usable_pairs": 4_287_000,
    "attempts not reported": 4_800_000,
    "second or third attempt missing": 218_000,
    "doping disqualification": 3_100,
    "unsanctioned meet": 19_600,
    "same lifts listed twice": 339_000,
    "zero-weight attempt": 0,
    "third lighter than second": 19,
    "no increase after a made second": 7,
} | dict.fromkeys(release_check.RATE_FIELDS, 0.5)
SAME |= {"rules": release_check.RULES}
LAST = {"release_id": "2024-01-13-aaa111"} | {field: str(value) for field, value in SAME.items()}


@pytest.mark.parametrize(
    "change",
    [
        {},
        # The busiest week since 2023, and four such weeks in one release.
        {"row_count": 4_120_000, "usable_pairs": 4_310_000, "squat_missed_rate": 0.5005},
        {"row_count": 4_180_000, "usable_pairs": 4_372_000, "squat_missed_rate": 0.502},
        # A small correction
        {"row_count": 4_095_000, "usable_pairs": 4_280_000},
        # The busiest week of every exclusion reason since 2023, and some cancelled results
        {
            "attempts not reported": 4_832_000,
            "second or third attempt missing": 219_200,
            "doping disqualification": 3_120,
            "unsanctioned meet": 20_700,
            "same lifts listed twice": 341_200,
            "third lighter than second": 22,
        },
        {"unsanctioned meet": 19_000, "doping disqualification": 3_080},
    ],
)
def test_normal_changes_pass(change):
    compare(SAME | change, LAST)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"row_count": 4_050_000}, "row_count went from 4,100,000 to 4,050,000"),
        ({"row_count": 4_300_000}, "row_count"),
        ({"usable_pairs": 4_243_000}, "usable_pairs .* \\(-1.03%\\)"),
        ({"usable_pairs": 4_500_000}, "usable_pairs"),
        ({"bench_made_rate": 0.504}, "bench_made_rate went from 50.00% to 50.40%"),
        ({"deadlift_missed_rate": 0}, "deadlift_missed_rate"),
        # Too small for the limits on rows and pairs
        ({"attempts not reported": 5_000_000}, "attempts not reported"),
        ({"second or third attempt missing": 223_000}, "went from 218,000 to 223,000"),
        ({"unsanctioned meet": 24_000}, "unsanctioned meet"),
        ({"same lifts listed twice": 320_000}, "same lifts listed twice"),
        # The code for failed drug tests has disappeared, so these lifts would count.
        ({"doping disqualification": 0}, "doping disqualification went from 3,100 to 0"),
    ],
)
def test_strong_changes_stop_the_release(change, message):
    with pytest.raises(SuspiciousChangeError, match=message):
        compare(SAME | change, LAST)


@pytest.mark.parametrize("new_baseline", ["false", "true"])
@pytest.mark.parametrize("reason", release_check.DATA_ERRORS)
def test_impossible_attempts_stop_every_release(monkeypatch, reason, new_baseline):
    monkeypatch.setenv("NEW_BASELINE", new_baseline)
    check_data_errors(SAME)
    check_data_errors(SAME | {reason: 50})
    with pytest.raises(SuspiciousChangeError, match=f"5,000 lifts with '{reason}'"):
        check_data_errors(SAME | {reason: 5_000})


@pytest.mark.parametrize("old_rules", ["1 (first listing counts for duplicates)", "", None])
def test_numbers_counted_with_other_rules_are_never_compared(old_rules):
    with pytest.raises(SuspiciousChangeError, match="own counting rules changed"):
        compare(SAME, LAST | {"rules": old_rules})


def test_every_exclusion_reason_has_a_limit():
    sql = config.DBT_RESULTS_FILE.parents[1] / "models/intermediate/int_attempt_checks.sql"
    reasons = re.findall(r"then '(.+?)'", sql.read_text(encoding="utf-8"))
    assert sorted(reasons) == sorted(release_check.EXCLUSION_FIELDS)
