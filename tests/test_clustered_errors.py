import math

import duckdb
import pytest

from checks.clustered_errors import compare_errors


def compare(lifters: list[list[bool]]) -> dict:
    """Put the attempts of some invented lifters into one group and compare its errors."""
    attempts = [(name, good) for name, tries in enumerate(lifters) for good in tries]
    connection = duckdb.connect()
    connection.execute("create table results (result_id int, name text, good boolean)")
    connection.executemany(
        "insert into results values (?, ?, ?)",
        [(number, f"Test Lifter {name}", good) for number, (name, good) in enumerate(attempts)],
    )
    connection.execute(
        """
        create view stg_opl__results as select result_id, name as lifter_name from results;
        create view int_third_attempts as
        select
            result_id, 'squat' as lift, 'made' as second_attempt, 'up to 2.5 kg' as jump_bin,
            'M' as sex, '83' as weight_class, 'Raw' as equipment, good as is_success
        from results;
        create view mart_third_attempt_success as
        select
            'some group' as group_id, 'squat' as lift, 'made' as second_attempt,
            'up to 2.5 kg' as jump_bin, 'M' as sex, '83' as weight_class, 'Raw' as equipment,
            count(*) as attempts, avg(good::int) as success_rate
        from results;
        """
    )
    return compare_errors(connection)[0]


def test_lifters_who_appear_once_change_almost_nothing():
    group = compare([[True]] * 150 + [[False]] * 50)
    assert group["simple_error"] == pytest.approx(math.sqrt(0.75 * 0.25 / 200))
    # Only the small-sample factor is left.
    assert group["difference"] == pytest.approx(math.sqrt(200 / 199) - 1)


def test_repeated_results_count_as_one():
    # Every lifter has the same result four times, so there are 200 facts and not 800.
    group = compare([[True] * 4] * 150 + [[False] * 4] * 50)
    assert group["clustered_error"] == pytest.approx(math.sqrt(0.75 * 0.25 / 199))
    assert group["difference"] == pytest.approx(math.sqrt(4 * 200 / 199) - 1)


def test_lifters_of_different_size():
    # Worked out by hand: rate 0.5, deviations 0.5, -0.5, 1 and -1, so the sum of squares is 2.5.
    group = compare([[True], [False], [True, True], [False, False]])
    assert group["clustered_error"] == pytest.approx(math.sqrt(4 / 3 * 2.5) / 6)
