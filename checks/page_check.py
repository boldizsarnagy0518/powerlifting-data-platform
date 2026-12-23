"""Open the finished page in a browser and compare every number on it with the marts.

Run with: uv run python -m checks.page_check

The marts are read straight from the warehouse and not from the JSON files, so a mistake in
the export or in the page's JavaScript shows up here. Needs Chrome or Edge.
"""

import re
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from itertools import product
from pathlib import Path

import duckdb
from playwright.sync_api import Error, Page, sync_playwright

from pipeline import config

SITE_DIR = Path("site")
LIFT_WORDS = {"squat": "squats", "bench": "bench presses", "deadlift": "deadlifts"}
EQUIPMENT = ["All", "Raw", "Wraps", "Single-ply", "Multi-ply"]

# For each view: set the filters like a visitor does, select every column and read the texts.
# All views are read in one call, because the browser would draw each of them otherwise.
READ_VIEWS = """
views => views.map(([lift, second, sex, weightClass, equipment]) => {
    const find = (id) => document.getElementById(id);
    const set = (id, value) => {
        find(id).value = value;
        find(id).dispatchEvent(new Event("change", { bubbles: true }));
    };
    document.querySelector(`input[name=lift][value=${lift}]`).click();
    set("second", second);
    set("sex", sex);
    if (sex !== "All") set("weight-class", weightClass);
    set("equipment", equipment);
    const row = (tr) => [...tr.children].map((cell) => cell.textContent);
    return {
        chosen: ["second", "sex", "weight-class", "equipment"].map((id) => find(id).value),
        table: [...document.querySelectorAll("#numbers tr")].map(row),
        columns: [...document.querySelectorAll(".column")].map((column) => {
            column.querySelector("input").click();
            return {
                jump: column.querySelector("input").value,
                white: column.querySelectorAll("circle.white").length,
                red: column.querySelectorAll("circle.red").length,
                good: column.querySelector(".good").textContent,
                label: column.querySelector(".jump").textContent,
                attempts: column.querySelector(".attempts").textContent,
                spoken: column.querySelector("input").getAttribute("aria-label"),
                sentence: find("sentence").textContent,
                detail: find("detail").textContent,
            };
        }),
    };
})
"""
# Tables, and boxes around them, that are wider than the space they have.
READ_WIDE_TABLES = """
() => {
    document.querySelectorAll("details").forEach((details) => { details.open = true; });
    const wide = [...document.querySelectorAll("table")].filter((table) => {
        const box = table.parentElement;
        return table.offsetWidth > box.clientWidth || box.scrollWidth > box.clientWidth;
    });
    const page = document.documentElement;
    return [
        ...wide.map((table) => table.querySelector("tbody").id),
        ...(page.scrollWidth > page.clientWidth ? ["the whole page"] : []),
    ];
}
"""
READ_TABLE = "rows => rows.map(tr => [...tr.children].map(cell => cell.textContent))"


class Handler(SimpleHTTPRequestHandler):
    """Serves the page, with the data from the folder that the export wrote to."""

    def translate_path(self, path: str) -> str:
        if path.startswith("/data/"):
            return str(config.SITE_DATA_DIR / Path(path).name)
        return super().translate_path(path)

    def log_message(self, *args) -> None:
        pass


class Comparison:
    """Counts the numbers that were compared and keeps the differences."""

    def __init__(self) -> None:
        self.compared = 0
        self.differences: list[str] = []

    def same(self, place: str, shown, expected) -> None:
        self.compared += 1
        if shown != expected:
            self.differences.append(f"{place}: page has {shown!r}, marts have {expected!r}")

    def share(self, place: str, shown: str, part: float, whole: float = 1) -> None:
        """Check a rounded percentage, such as "65.6%", against the exact share."""
        self.compared += 1
        exact = 100 * part / whole
        digits = len(shown.rstrip("%").partition(".")[2])
        if not shown.endswith("%") or abs(float(shown[:-1]) - exact) > 0.5 / 10**digits + 1e-9:
            self.differences.append(f"{place}: page has {shown!r}, marts have {exact:.4f}%")


def percentages(text: str) -> list[str]:
    return re.findall(r"[\d.]+%", text.replace("95% interval", ""))


def check_main_page(page: Page, connection: duckdb.DuckDBPyConnection, result: Comparison) -> None:
    columns = "lift, sex, weight_class, equipment, second_attempt"
    published = {
        tuple(row[:6]): row[6:]
        for row in connection.execute(
            f"select {columns}, jump_bin, attempts, successes, ci_low, ci_high "
            "from mart_third_attempt_success"
        ).fetchall()
    }
    jumps = {"made": [], "missed": []}
    limits = {}
    for second, jump, over, up_to in connection.execute(
        "select second_attempt, jump_bin, over_kg::double, up_to_kg::double "
        "from jump_bins order by bin_order"
    ).fetchall():
        jumps[second].append(jump)
        # "Up to 2.5" and "over 15" are clear. A group between two limits has to name both.
        if over > 0 and up_to < 1000:
            limits[jump] = (f"{over:g}", f"{up_to:g}")
    people = [("All", "All"), ("M", "All"), ("F", "All")]
    people += connection.execute(
        "select sex, weight_class from weight_classes order by sex, class_order"
    ).fetchall()

    filters = [
        [lift, second, sex, weight_class, equipment]
        for lift, second, (sex, weight_class), equipment in product(
            LIFT_WORDS, jumps, people, EQUIPMENT
        )
    ]
    seen = set()
    for view_filters, view in zip(filters, page.evaluate(READ_VIEWS, filters), strict=True):
        lift, second, sex, weight_class, equipment = view_filters
        name = f"{lift}, {sex}, {weight_class}, {equipment}, {second}"
        result.same(f"{name}: filters", view["chosen"], view_filters[1:])
        result.same(f"{name}: columns", [c["jump"] for c in view["columns"]], jumps[second])
        result.same(f"{name}: table", [row[0] for row in view["table"]], jumps[second])

        for column, row in zip(view["columns"], view["table"], strict=True):
            place = f"{name}, {column['jump']}"
            key = (lift, sex, weight_class, equipment, second, column["jump"])
            lights = (column["white"], column["red"])
            if column["jump"] in limits:
                over, up_to = limits[column["jump"]]
                result.same(f"{place}: label", column["label"], f">{over}–{up_to}")
                words = f"after adding more than {over} and up to {up_to} kg."
                text = column["sentence"] + column["detail"]
                # The message for a view without any large group names no jump.
                if not column["detail"].startswith("Every column"):
                    result.same(f"{place}: jump in words", words in text, True)
            if key not in published:
                result.same(f"{place}: lights", lights, (0, 0))
                result.same(f"{place}: number", column["good"], "–")
                result.same(f"{place}: table", row[2:], ["not shown"] * 3)
                result.same(f"{place}: sentence", column["sentence"], "Too few attempts to show.")
                continue

            seen.add(key)
            attempts, successes, low, high = published[key]
            count = f"{attempts:,}"
            good = column["good"]
            result.same(f"{place}: lights", lights, (int(good), 100 - int(good)))
            result.share(f"{place}: number", f"{good}%", successes, attempts)
            result.same(f"{place}: attempts", column["attempts"], count)
            spoken = f"{column['jump']}: {good} of 100 good, {count} attempts"
            result.same(f"{place}: spoken label", column["spoken"], spoken)

            start = f"{good} of 100 third {LIFT_WORDS[lift]} were good "
            result.same(f"{place}: sentence", column["sentence"][: len(start)], start)
            result.same(f"{place}: detail", f" of {count} attempts " in column["detail"], True)
            result.same(f"{place}: table counts", row[1:3], [count, f"{successes:,}"])
            for text in (column["detail"], " ".join(row[3:])):
                rate, shown_low, shown_high = percentages(text)
                result.share(f"{place}: rate", rate, successes, attempts)
                result.share(f"{place}: interval", shown_low, low)
                result.share(f"{place}: interval", shown_high, high)

    result.same("Published groups that the page never shows", set(published) - seen, set())
    usable = connection.execute(
        "select sum(lifts)::bigint from mart_exclusions where status = 'usable'"
    ).fetchone()[0]
    source = page.locator("#source").text_content()
    result.same("Usable attempts", f" {usable:,} usable" in source, True)


def check_data_quality(
    page: Page, connection: duckdb.DuckDBPyConnection, result: Comparison
) -> None:
    def table(name: str) -> list[list[str]]:
        return page.locator(f"#{name} tr").evaluate_all(READ_TABLE)

    def compare(place: str, shown: list[list[str]], query: str) -> None:
        """The query returns the label, the count shown, and the two parts of the share."""
        expected = connection.execute(query).fetchall()
        result.same(f"{place}: rows", len(shown), len(expected))
        by_label = {str(row[0]): row[1:] for row in expected}
        for label, count, share in shown:
            number, part, whole = by_label[label]
            result.same(f"{place}, {label}", count, f"{number:,}")
            result.share(f"{place}, {label}", share, part, whole)

    compare(
        "Lifts used",
        table("exclusions"),
        "select status, sum(lifts)::bigint, sum(lifts)::bigint, "
        "(select sum(lifts)::bigint from mart_exclusions) from mart_exclusions group by status",
    )
    compare(
        "Missing values",
        table("missing-values"),
        "select replace(column_name, '_', ' '), missing_rows, missing_rows, total_rows "
        "from mart_missing_values",
    )
    coverage = (
        "sum(lifts)::bigint, sum(lifts_with_attempts)::bigint, sum(lifts)::bigint "
        "from mart_attempt_coverage"
    )
    compare(
        "Coverage by year",
        table("years"),
        f"select meet_year, {coverage} where meet_year >= 2000 group by meet_year",
    )
    if page.locator("#show-all").is_visible():
        page.click("#show-all")
    years = connection.execute("select distinct meet_year from mart_attempt_coverage").fetchall()
    for year in ["All", *(str(row[0]) for row in years)]:
        page.select_option("#year", year)
        where = "" if year == "All" else f"where meet_year = {year}"
        compare(
            f"Coverage by federation, {year}",
            table("federations"),
            f"select federation, {coverage} {where} group by federation",
        )

    shown_groups, all_groups, shown_attempts, all_attempts = connection.execute(
        "select sum(shown_groups)::bigint, sum(all_groups)::bigint, "
        "sum(shown_attempts)::bigint, sum(all_attempts)::bigint from mart_group_sizes"
    ).fetchone()
    text = page.locator("#group-sizes").text_content()
    result.same("All groups", f"there are {all_groups:,} groups" in text, True)
    result.same("Shown groups", f"the {shown_groups:,} groups" in text, True)
    result.share("Attempts in shown groups", percentages(text)[0], shown_attempts, all_attempts)

    tests = len(table("checks"))
    text = page.locator("#check-count").text_content()
    result.same("Checks", f"passed {tests} of {tests} automatic checks" in text, True)


def check_releases(page: Page, connection: duckdb.DuckDBPyConnection, result: Comparison) -> None:
    cursor = connection.execute("select * from mart_release_comparison")
    names = [column[0] for column in cursor.description]
    release = dict(zip(names, cursor.fetchone(), strict=True))
    text = page.locator("main").inner_text()
    date = release["release_date"]
    for part in (
        f"release of {date.day} {date:%B %Y}",
        f"revision {release['revision']} and {release['row_count']:,} results",
        f"another result: {release['results_sharing_a_key']:,} in this release",
    ):
        result.same(f"Release text '{part}'", part in text, True)

    expected = []
    if release["previous_release_id"]:
        result.same("Previous release", release["previous_release_id"] in text, True)
        kinds = ("added", "changed", "removed", "unchanged")
        expected = [[kind, f"{release[kind]:,}"] for kind in kinds]
    else:
        result.same("First release", "This is the first release tracked here" in text, True)
    result.same("Changes", page.locator("#change-rows tr").evaluate_all(READ_TABLE), expected)


def check_width(page: Page, path: str, result: Comparison) -> None:
    for lift in page.locator("#lifts label").all() or [None]:
        if lift:
            lift.click()
        wide = page.evaluate(READ_WIDE_TABLES)
        result.same(f"Too wide for 320 px on /{path}", wide, [])


def launch_browser(playwright):
    try:
        return playwright.chromium.launch(channel="chrome")
    except Error:
        return playwright.chromium.launch(channel="msedge")


def compare_page_with_marts() -> Comparison:
    result = Comparison()
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(SITE_DIR)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    address = f"http://127.0.0.1:{server.server_port}/"
    checks = {
        "": check_main_page,
        "data-quality/": check_data_quality,
        "releases/": check_releases,
    }
    try:
        with (
            duckdb.connect(str(config.WAREHOUSE_FILE), read_only=True) as connection,
            sync_playwright() as playwright,
            launch_browser(playwright) as browser,
        ):
            for path, check in checks.items():
                page = browser.new_page(viewport={"width": 320, "height": 700})
                problems, requests = [], []
                page.on("console", lambda message, found=problems: found.append(message.text))
                page.on("pageerror", lambda error, found=problems: found.append(str(error)))
                page.on("request", lambda request, found=requests: found.append(request.url))
                page.goto(address + path, wait_until="networkidle")
                # The first view has the longest numbers, the last one has hidden groups.
                check_width(page, path, result)
                check(page, connection, result)
                check_width(page, path, result)
                outside = [url for url in requests if not url.startswith(address)]
                result.same(f"Browser messages on /{path}", problems, [])
                result.same(f"Requests to other sites on /{path}", outside, [])
                page.close()
    finally:
        server.shutdown()
        server.server_close()
    return result


def main() -> None:
    result = compare_page_with_marts()
    for difference in result.differences[:20]:
        print(difference)
    print(f"{result.compared:,} values compared, {len(result.differences)} differences")
    if result.differences:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
