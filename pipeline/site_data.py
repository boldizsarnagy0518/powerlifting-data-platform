"""Turn the published marts into one JSON file per page.

The files hold counts and interval limits. The page works out the percentages itself, and
checks/page_check.py compares what it shows with the marts.
"""

from pathlib import Path

import duckdb
import yaml

DBT_PROJECT_FILE = Path("transform/dbt_project.yml")


def rows(connection: duckdb.DuckDBPyConnection, query: str) -> list[dict]:
    """Run a query and return one dictionary per row."""
    cursor = connection.execute(query)
    names = [column[0] for column in cursor.description]
    return [dict(zip(names, values, strict=True)) for values in cursor.fetchall()]


def third_attempts(connection: duckdb.DuckDBPyConnection) -> dict:
    """The main result. A jump size without an entry had too few attempts to be shown."""
    jumps = {"made": [], "missed": []}
    for row in rows(connection, "select * from jump_bins order by bin_order"):
        jumps[row["second_attempt"]].append(row["jump_bin"])

    weight_classes = {"M": [], "F": []}
    for row in rows(connection, "select * from weight_classes order by class_order"):
        weight_classes[row["sex"]].append(row["weight_class"])

    groups = {}
    for row in rows(connection, "select * from mart_third_attempt_success order by group_id"):
        group = "|".join(
            row[column] for column in ("lift", "sex", "weight_class", "equipment", "second_attempt")
        )
        groups.setdefault(group, {})[row["jump_bin"]] = [
            row["attempts"],
            row["successes"],
            # The page shows one decimal of a percentage. Rounding twice could change it.
            round(row["ci_low"], 3),
            round(row["ci_high"], 3),
        ]

    release = rows(connection, "select release_date from mart_release_comparison")[0]
    lifts_in_file = {
        row["status"]: row["lifts"]
        for row in rows(
            connection,
            "select status, sum(lifts)::bigint as lifts from mart_exclusions group by 1 order by 1",
        )
    }
    settings = yaml.safe_load(DBT_PROJECT_FILE.read_text(encoding="utf-8"))
    return {
        "release_date": release["release_date"].isoformat(),
        "usable_attempts": lifts_in_file["usable"],
        "lifts_in_file": lifts_in_file,
        "min_group_size": settings["vars"]["min_group_size"],
        "jumps": jumps,
        "weight_classes": weight_classes,
        "groups": groups,
    }


def data_quality(connection: duckdb.DuckDBPyConnection, tests: list[dict]) -> dict:
    coverage = {}
    for row in rows(connection, "select * from mart_attempt_coverage order by coverage_id"):
        coverage.setdefault(row["federation"], []).append(
            [row["meet_year"], row["lifts"], row["lifts_with_attempts"]]
        )
    return {
        "release": releases(connection),
        "exclusions": rows(
            connection,
            """
            select status, sum(lifts)::bigint as lifts
            from mart_exclusions
            group by status
            order by status = 'usable' desc, lifts desc
            """,
        ),
        "group_sizes": rows(
            connection,
            """
            select
                sum(all_groups)::bigint as all_groups,
                sum(shown_groups)::bigint as shown_groups,
                sum(all_attempts)::bigint as all_attempts,
                sum(shown_attempts)::bigint as shown_attempts
            from mart_group_sizes
            """,
        )[0],
        "coverage": coverage,
        "missing_values": rows(
            connection,
            """
            select column_name, total_rows, missing_rows
            from mart_missing_values
            order by missing_share desc, column_name
            """,
        ),
        "tests": tests,
    }


def releases(connection: duckdb.DuckDBPyConnection) -> dict:
    release = rows(connection, "select * from mart_release_comparison")[0]
    return release | {"release_date": release["release_date"].isoformat()}
