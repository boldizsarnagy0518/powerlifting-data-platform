"""Stop a release whose main numbers moved more than normal weeks can explain."""

import os

import duckdb

# Our own counting rules, see docs/DOMAIN_RULES.md. When one changes, raise the number and say what
# changed. The text goes into release_log.csv. Numbers that were counted with other rules are
# never compared, so our own change cannot look like a change in the source.
RULES = "2 (least supportive equipment counts for duplicates, zero-weight attempts are left out)"

# Since 2023 the busiest week added 0.5% to rows and pairs and moved a rate by 0.05 points at most.
MAX_GROWTH = 0.02
MAX_LOSS = 0.005
MAX_RATE_CHANGE = 0.003

# How much the number of lifts left out for a reason may change, up or down. About four times the
# busiest week since 2023, which had 31,892, 1,158, 20, 1,011 and 2,161 of them.
MAX_EXCLUSION_CHANGE = {
    "attempts not reported": 130_000,
    "second or third attempt missing": 4_500,
    "doping disqualification": 100,
    "unsanctioned meet": 4_000,
    "same lifts listed twice": 9_000,
}
# Impossible attempts are mistakes in the file. All years together have 0, 19 and 7 of them, so
# more than 50 of one kind always stop the release, even with NEW_BASELINE.
DATA_ERRORS = [
    "zero-weight attempt",
    "third lighter than second",
    "no increase after a made second",
]
MAX_DATA_ERRORS = 50

COUNT_FIELDS = ["row_count", "usable_pairs"]
EXCLUSION_FIELDS = [*MAX_EXCLUSION_CHANGE, *DATA_ERRORS]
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
    exclusions = connection.execute(
        """
        select status, sum(lifts)::bigint
        from mart_exclusions
        where status != 'usable'
        group by status
        """
    ).fetchall()
    return (
        {"rules": RULES, "row_count": row_count, "usable_pairs": pairs}
        | rates
        | dict.fromkeys(EXCLUSION_FIELDS, 0)
        | dict(exclusions)
    )


def check_data_errors(current: dict) -> None:
    """Needs no earlier release, so a new baseline does not switch it off."""
    for reason in DATA_ERRORS:
        if current[reason] > MAX_DATA_ERRORS:
            raise SuspiciousChangeError(
                f"{current[reason]:,} lifts with '{reason}', which is impossible in a meet. "
                f"The file seems to be damaged (limit: {MAX_DATA_ERRORS})."
            )


def compare(current: dict, last: dict) -> None:
    """Compare with the last published release, as it is written in release_log.csv."""
    if last["rules"] != RULES:
        raise SuspiciousChangeError(
            f"Our own counting rules changed since {last['release_id']}, so its numbers cannot be "
            f"compared. Old: {last['rules'] or 'unknown'}. New: {RULES}. "
            "Start one run by hand with NEW_BASELINE=true."
        )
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
    for reason, limit in MAX_EXCLUSION_CHANGE.items():
        if abs(current[reason] - int(last[reason])) > limit:
            problems.append(f"{reason} went from {int(last[reason]):,} to {current[reason]:,}")
    if problems:
        raise SuspiciousChangeError(
            f"Strong change since {last['release_id']}: {'; '.join(problems)}. "
            "If the change is real, run again with NEW_BASELINE=true."
        )
