import duckdb

from pipeline import site_data

# A real group from December 2026 (bench press, men, 120+ kg, made second, >5 to 7.5 kg).
# The upper limit of its interval is just above 54.05%, so one decimal gives 54.1%.
CI_LOW = 0.5249542478082999
CI_HIGH = 0.5405000337154677


def shown_on_the_page(share: float) -> str:
    """The same as percent() in site/format.js, which rounds to one decimal."""
    return f"{share * 100:.1f}%"


def test_interval_limits_are_not_rounded_twice():
    connection = duckdb.connect()
    connection.execute(
        f"""
        create table jump_bins as
        select 'made' as second_attempt, '>5 to 7.5 kg' as jump_bin, 3 as bin_order;
        create table weight_classes as
        select 'M' as sex, '120+' as weight_class, 1 as class_order;
        create table mart_release_comparison as select date '2026-12-19' as release_date;
        create table mart_exclusions as select 'usable' as status, 15824 as lifts;
        create table mart_third_attempt_success as
        select
            'bench | M | 120+ | All | made | >5 to 7.5 kg' as group_id,
            'bench' as lift, 'M' as sex, '120+' as weight_class, 'All' as equipment,
            'made' as second_attempt, '>5 to 7.5 kg' as jump_bin,
            15824 as attempts, 8430 as successes,
            {CI_LOW}::double as ci_low, {CI_HIGH}::double as ci_high;
        """
    )
    groups = site_data.third_attempts(connection)["groups"]
    attempts, successes, low, high = groups["bench|M|120+|All|made"][">5 to 7.5 kg"]
    assert (attempts, successes) == (15824, 8430)
    assert shown_on_the_page(low) == shown_on_the_page(CI_LOW) == "52.5%"
    assert shown_on_the_page(high) == shown_on_the_page(CI_HIGH) == "54.1%"
