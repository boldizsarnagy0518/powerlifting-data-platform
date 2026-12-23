"""Stop a release whose main numbers moved more than normal weeks can explain."""

import os

import duckdb

# Since 2023 the busiest week added 0.5% to rows and pairs and moved a rate by 0.05 points at most.
MAX_GROWTH = 0.02
MAX_LOSS = 0.005
MAX_RATE_CHANGE = 0.003

COUNT_FIELDS = ["row_count", "usable_pairs"]
# The six largest groups: each lift after a made and after a missed second attempt.
RATE_FIELDS = [
    f"{lift}_{second}_rate"
    for lift in ("squat", "bench", "deadlift")
    for second in ("made", "missed")
]


class SuspiciousChangeError(Exception):
    """The release differs too much from the last published one."""


def is_new_baseline() -> bool:
    """True when somebody decided to accept this release without a comparison."""
    return os.environ.get("NEW_BASELINE") == "true"


def measure(connection: duckdb.DuckDBPyConnection, row_count: int) -> dict:
    """The numbers of the current release that the next one is compared with."""
    groups = connection.execute(
        """
        select lift || '_' || second_attempt || '_rate', count(*), round(avg(is_success::int), 5)
        from int_third_attempts
        group by lift, second_attempt
        """
    ).fetchall()
    pairs = sum(attempts for _, attempts, _ in groups)
    # A group without attempts gets a rate of 0, so a lift that vanished is a strong change.
    rates = dict.fromkeys(RATE_FIELDS, 0) | {name: rate for name, _, rate in groups}
    return {"row_count": row_count, "usable_pairs": pairs} | rates


def compare(current: dict, last: dict) -> None:
    """Compare with the last published release, as it is written in release_log.csv."""
    problems = []
    for field in COUNT_FIELDS:
        change = current[field] / int(last[field]) - 1
        if not -MAX_LOSS <= change <= MAX_GROWTH:
            problems.append(
                f"{field} went from {int(last[field]):,} to {current[field]:,} ({change:+.2%})"
            )
    for field in RATE_FIELDS:
        change = current[field] - float(last[field])
        if abs(change) > MAX_RATE_CHANGE:
            problems.append(f"{field} went from {float(last[field]):.2%} to {current[field]:.2%}")
    if problems:
        raise SuspiciousChangeError(
            f"Strong change since {last['release_id']}: {'; '.join(problems)}. "
            "If the change is real, run again with NEW_BASELINE=true."
        )
