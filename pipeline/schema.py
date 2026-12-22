"""The columns we expect in the OpenPowerlifting bulk CSV, with DuckDB types.

Definitions: https://openpowerlifting.gitlab.io/opl-csv/bulk-csv-docs.html
MeetTown is in the file but not in that document.
"""

KG = "DECIMAL(7,2)"

COLUMNS = {
    "Name": "VARCHAR",
    "Sex": "VARCHAR",
    "Event": "VARCHAR",
    "Equipment": "VARCHAR",
    "Age": "DOUBLE",
    "AgeClass": "VARCHAR",
    "BirthYearClass": "VARCHAR",
    "Division": "VARCHAR",
    "BodyweightKg": KG,
    "WeightClassKg": "VARCHAR",  # text, because of classes such as "90+"
    "Squat1Kg": KG,
    "Squat2Kg": KG,
    "Squat3Kg": KG,
    "Squat4Kg": KG,
    "Best3SquatKg": KG,
    "Bench1Kg": KG,
    "Bench2Kg": KG,
    "Bench3Kg": KG,
    "Bench4Kg": KG,
    "Best3BenchKg": KG,
    "Deadlift1Kg": KG,
    "Deadlift2Kg": KG,
    "Deadlift3Kg": KG,
    "Deadlift4Kg": KG,
    "Best3DeadliftKg": KG,
    "TotalKg": KG,
    "Place": "VARCHAR",  # text, because of codes such as "DQ"
    "Dots": "DOUBLE",
    "Wilks": "DOUBLE",
    "Glossbrenner": "DOUBLE",
    "Goodlift": "DOUBLE",
    "Tested": "VARCHAR",
    "Country": "VARCHAR",
    "State": "VARCHAR",
    "Federation": "VARCHAR",
    "ParentFederation": "VARCHAR",
    "Date": "DATE",
    "MeetCountry": "VARCHAR",
    "MeetState": "VARCHAR",
    "MeetTown": "VARCHAR",
    "MeetName": "VARCHAR",
    "Sanctioned": "VARCHAR",
}
