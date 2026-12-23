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
    -- Nobody attempts 0 kg. Such a value becomes empty here, and the lift is left out later
    -- under its own reason.
    nullif(Squat1Kg, 0) as squat_1_kg,
    nullif(Squat2Kg, 0) as squat_2_kg,
    nullif(Squat3Kg, 0) as squat_3_kg,
    nullif(Squat4Kg, 0) as squat_4_kg,
    coalesce(0 in (Squat1Kg, Squat2Kg, Squat3Kg, Squat4Kg), false) as squat_has_zero,
    Best3SquatKg as squat_best_kg,
    nullif(Bench1Kg, 0) as bench_1_kg,
    nullif(Bench2Kg, 0) as bench_2_kg,
    nullif(Bench3Kg, 0) as bench_3_kg,
    nullif(Bench4Kg, 0) as bench_4_kg,
    coalesce(0 in (Bench1Kg, Bench2Kg, Bench3Kg, Bench4Kg), false) as bench_has_zero,
    Best3BenchKg as bench_best_kg,
    nullif(Deadlift1Kg, 0) as deadlift_1_kg,
    nullif(Deadlift2Kg, 0) as deadlift_2_kg,
    nullif(Deadlift3Kg, 0) as deadlift_3_kg,
    nullif(Deadlift4Kg, 0) as deadlift_4_kg,
    coalesce(0 in (Deadlift1Kg, Deadlift2Kg, Deadlift3Kg, Deadlift4Kg), false) as deadlift_has_zero,
    Best3DeadliftKg as deadlift_best_kg

from {{ source('opl', 'results') }}
