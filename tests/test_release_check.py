import pytest

from pipeline import release_check
from pipeline.release_check import SuspiciousChangeError, compare

# What a line of release_log.csv says. The values are close to the real ones of December 2026.
LAST = {
    "release_id": "2024-01-13-aaa111",
    "row_count": "4100000",
    "usable_pairs": "4287000",
} | dict.fromkeys(release_check.RATE_FIELDS, "0.5")
SAME = {"row_count": 4_100_000, "usable_pairs": 4_287_000} | dict.fromkeys(
    release_check.RATE_FIELDS, 0.5
)


@pytest.mark.parametrize(
    "change",
    [
        {},
        # The busiest week since 2023, and four such weeks in one release.
        {"row_count": 4_120_000, "usable_pairs": 4_310_000, "squat_missed_rate": 0.5005},
        {"row_count": 4_180_000, "usable_pairs": 4_372_000, "squat_missed_rate": 0.502},
        # A small correction
        {"row_count": 4_095_000, "usable_pairs": 4_280_000},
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
    ],
)
def test_strong_changes_stop_the_release(change, message):
    with pytest.raises(SuspiciousChangeError, match=message):
        compare(SAME | change, LAST)
