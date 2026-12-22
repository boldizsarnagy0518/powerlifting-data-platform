-- How often a federation reports single attempts, per year.
-- Attempts count as reported when at least one of the first three is known.

select
    federation || ' ' || year(meet_date) as coverage_id,
    federation,
    year(meet_date) as meet_year,
    count(*) as lifts,
    count(coalesce(attempt_1_kg, attempt_2_kg, attempt_3_kg)) as lifts_with_attempts,
    count(coalesce(attempt_1_kg, attempt_2_kg, attempt_3_kg)) / count(*) as coverage

from {{ ref('int_lift_results') }}
group by federation, year(meet_date)
