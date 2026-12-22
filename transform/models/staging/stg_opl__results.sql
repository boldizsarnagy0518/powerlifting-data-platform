-- One row per line of the raw CSV. Only renames columns and fills in documented defaults.

select
    source_row_number as result_id,

    Name as lifter_name,
    Sex as sex,
    Age as age,
    BodyweightKg as bodyweight_kg,
    Country as lifter_country,

    Federation as federation,
    Date as meet_date,
    MeetCountry as meet_country,
    MeetState as meet_state,
    MeetTown as meet_town,
    MeetName as meet_name,
    -- The documentation says that an empty value means "Yes".
    coalesce(Sanctioned, 'Yes') = 'Yes' as is_sanctioned,

    Event as event,
    Equipment as equipment,
    Division as division,
    WeightClassKg as reported_weight_class,
    Place as place,
    TotalKg as total_kg,

    -- Attempts are signed: a negative weight is a missed lift.
    Squat1Kg as squat_1_kg,
    Squat2Kg as squat_2_kg,
    Squat3Kg as squat_3_kg,
    Squat4Kg as squat_4_kg,
    Best3SquatKg as squat_best_kg,
    Bench1Kg as bench_1_kg,
    Bench2Kg as bench_2_kg,
    Bench3Kg as bench_3_kg,
    Bench4Kg as bench_4_kg,
    Best3BenchKg as bench_best_kg,
    Deadlift1Kg as deadlift_1_kg,
    Deadlift2Kg as deadlift_2_kg,
    Deadlift3Kg as deadlift_3_kg,
    Deadlift4Kg as deadlift_4_kg,
    Best3DeadliftKg as deadlift_best_kg

from {{ source('opl', 'results') }}
