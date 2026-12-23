"""How much too narrow are the published intervals, because lifters appear more than once?

Run with: uv run python -m checks.clustered_errors

The page treats every attempt as independent. This script computes the standard error of every
published success rate a second time, with all attempts of one lifter in a group as one cluster:

    G / (G - 1) * sum over lifters of (successes - attempts * rate)^2 / all attempts^2

where G is the number of lifters. It prints how much larger that is than the simple standard
error. Different people who share a name count as one lifter, so the figures are a little high.
"""

from math import sqrt

import duckdb

from pipeline import config

COMPARE = """
with attempts as (
    select tries.*, results.lifter_name
    from int_third_attempts as tries
    join stg_opl__results as results on tries.result_id = results.result_id
),

lifters as (
    select
        lift,
        second_attempt,
        jump_bin,
        if(grouping(sex) = 1, 'All', sex) as sex,
        if(grouping(weight_class) = 1, 'All', weight_class) as weight_class,
        if(grouping(equipment) = 1, 'All', equipment) as equipment,
        count(*) as attempts,
        count(*) filter (where is_success) as successes
    from attempts
    group by
        lift, second_attempt, jump_bin, lifter_name,
        grouping sets (
            (sex, weight_class, equipment), (sex, weight_class), (sex, equipment),
            (sex), (equipment), ()
        )
)

select
    published.group_id,
    published.attempts,
    published.success_rate as rate,
    count(*) as lifters,
    sum(lifters.attempts)::bigint as attempts_found,
    sum((lifters.successes - lifters.attempts * published.success_rate) ^ 2) as squares
from mart_third_attempt_success as published
join lifters
    using (lift, second_attempt, jump_bin, sex, weight_class, equipment)
group by published.group_id, published.attempts, published.success_rate
"""


def compare_errors(connection: duckdb.DuckDBPyConnection) -> list[dict]:
    """One row per published group, with both standard errors and the difference between them."""
    cursor = connection.execute(COMPARE)
    names = [column[0] for column in cursor.description]
    groups = [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]
    for group in groups:
        attempts, rate, lifters = group["attempts"], group["rate"], group["lifters"]
        if group["attempts_found"] != attempts:
            raise ValueError(f"{group['group_id']}: the attempts of the lifters do not add up")
        group["simple_error"] = sqrt(rate * (1 - rate) / attempts)
        group["clustered_error"] = sqrt(lifters / (lifters - 1) * group["squares"]) / attempts
        group["difference"] = group["clustered_error"] / group["simple_error"] - 1
    return sorted(groups, key=lambda group: group["difference"])


def main() -> None:
    with duckdb.connect(str(config.WAREHOUSE_FILE), read_only=True) as connection:
        groups = compare_errors(connection)
        published = connection.execute("select count(*) from mart_third_attempt_success").fetchone()
    if len(groups) != published[0]:
        raise SystemExit(f"{len(groups)} of {published[0]} published groups were compared")

    fewest = min(group["lifters"] for group in groups)
    print(f"{len(groups):,} published groups, each with at least {fewest} lifters")
    for name, group in (
        ("Smallest", groups[0]),
        ("Median", groups[len(groups) // 2]),
        ("Largest", groups[-1]),
    ):
        print(f"{name}: {group['difference']:+.1%} ({group['group_id']})")


if __name__ == "__main__":
    main()
