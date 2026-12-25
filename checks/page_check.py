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
# What the page calls each group of jumps: the label, and the words in the big sentence.
JUMP_WORDS = {
    "up to 2.5 kg": ("2.5 kg", "after adding about 2.5 kg."),
    ">2.5 to 5 kg": ("5 kg", "after adding about 5 kg."),
    ">5 to 7.5 kg": ("7.5 kg", "after adding about 7.5 kg."),
    ">7.5 to 10 kg": ("10 kg", "after adding about 10 kg."),
    ">10 to 15 kg": ("12.5–15 kg", "after adding about 12.5 to 15 kg."),
    "over 15 kg": ("over 15 kg", "after adding more than 15 kg."),
    "same weight": ("same weight", "when the missed weight was repeated."),
    "up to 5 kg more": ("2.5 or 5 kg more", "after a miss, adding about 2.5 or 5 kg."),
    "over 5 kg more": ("over 5 kg more", "after a miss, adding more than 5 kg."),
}
STORY_STEPS = ["seconds", "thirds", "choice", "results", "why", "file"]
EQUIPMENT = ["All", "Raw", "Wraps", "Single-ply", "Multi-ply"]

# The names of the groups in the data, and older labels. Nobody should see them on the page.
READ_OLD_LABELS = """
() => {
    const spoken = [...document.querySelectorAll("[aria-label]")];
    const text = [document.body.textContent, ...spoken.map((node) => node.ariaLabel)].join(" ");
    const old = />\\s?[\\d.]+|up to 2\\.5 kg|up to \\+?5 kg|and up to|[\\d.]+ to 5 kg/g;
    return text.match(old) ?? [];
}
"""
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
# One step of the story: its words, and the lights of each pile. A pile stands over its caption
# and may be empty. The gap between two piles is wider than the gap between lights of one pile.
READ_STEP = """
name => {
    const kinds = ["white", "red", "off", "rule"];
    const find = (tag) => document.querySelector(`[data-step=${name}] ${tag}`).textContent;
    const at = (node, attribute) => Number(node.getAttribute(attribute));
    const captions = [...document.querySelectorAll("#field text")];
    const lights = [...document.querySelectorAll("#field circle")]
        .sort((a, b) => at(a, "cx") - at(b, "cx"));
    const groups = [];
    lights.forEach((light, i) => {
        const before = i === 0 ? -Infinity : at(lights[i - 1], "cx");
        if (at(light, "cx") - before > 3 * at(light, "r")) groups.push([]);
        groups.at(-1).push(light);
    });
    const piles = new Map(captions.map((caption) => [at(caption, "x"), [0, 0, 0, 0]]));
    for (const group of groups) {
        const middle = (at(group[0], "cx") + at(group.at(-1), "cx")) / 2;
        const nearest = [...piles.keys()]
            .reduce((a, b) => (Math.abs(b - middle) < Math.abs(a - middle) ? b : a));
        for (const light of group) {
            piles.get(nearest)[kinds.findIndex((kind) => light.classList.contains(kind))] += 1;
        }
    }
    return {
        heading: find("h2"),
        text: find("p"),
        piles: [...piles.values()],
        captions: captions.map((caption) => caption.textContent),
    };
}
"""
# The wall of years for every federation, chosen like a visitor does. An empty name means all.
READ_YEARS = """
names => names.map((name) => {
    const find = (id) => document.getElementById(id);
    // How many of the 100 lights are below the line. One row has four lights.
    const height = (line) => line && Math.round(
        100 - 4 * (Number(line.getAttribute("y")) + line.getAttribute("height") / 2));
    find("federation").value = name;
    find("federation").dispatchEvent(new Event("input", { bubbles: true }));
    return {
        sentence: find("year-sentence").textContent,
        detail: find("year-detail").textContent,
        table: [...document.querySelectorAll("#years tr")]
            .map((tr) => [...tr.children].map((cell) => cell.textContent)),
        columns: [...document.querySelectorAll("#year-wall > div")].map((column) => ({
            year: column.querySelector("span").textContent,
            number: column.querySelector("strong").textContent,
            white: column.querySelectorAll("circle.white").length,
            line: height(column.querySelector(".level.on")),
        })),
    };
})
"""
# A list with one row for each name: the name, the share, the count and the lights that are on.
# The lights are dashed lines, so each dot of a line is one unit long.
READ_LIST = """
rows => rows.map((row) => {
    const text = (tag) => row.querySelector(tag).textContent;
    const length = (line) => Math.round(line.getAttribute("x2") - line.getAttribute("x1") + 1);
    const lights = (kind) => [...row.querySelectorAll(`.strip .${kind}`)]
        .reduce((sum, line) => sum + length(line), 0);
    return {
        name: row.firstElementChild.textContent,
        share: text("strong"),
        count: text("span").match(/[\\d,]+/)[0],
        lights: row.querySelector(".strip") ? [lights("lit"), lights("rest")] : null,
        kind: row.querySelector("circle")?.getAttribute("class") ?? null,
    };
})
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

    def lights(self, place: str, shown: int, part: float, whole: float) -> None:
        """Check a number of lights out of 100 against the exact share."""
        self.share(place, f"{shown}%", part, whole)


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
    in_table = {}
    for second, jump, over, up_to in connection.execute(
        "select second_attempt, jump_bin, over_kg::double, up_to_kg::double "
        "from jump_bins order by bin_order"
    ).fetchall():
        jumps[second].append(jump)
        # "Same weight" and "over 15 kg" are clear. The other labels are the usual jump of the
        # group, so the table has to name both limits.
        label = JUMP_WORDS[jump][0]
        between = up_to > 0 and up_to < 1000
        in_table[jump] = f"{label} (more than {over:g}, up to {up_to:g})" if between else label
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
        rows = [in_table[jump] for jump in jumps[second]]
        result.same(f"{name}: table", [row[0] for row in view["table"]], rows)

        for column, row in zip(view["columns"], view["table"], strict=True):
            place = f"{name}, {column['jump']}"
            key = (lift, sex, weight_class, equipment, second, column["jump"])
            lights = (column["white"], column["red"])
            label, words = JUMP_WORDS[column["jump"]]
            result.same(f"{place}: label", column["label"], label)
            # The message for a view without any large group names no jump.
            if not column["detail"].startswith("Every column"):
                text = column["sentence"] + column["detail"]
                result.same(f"{place}: jump in words", words in text, True)
            if key not in published:
                result.same(f"{place}: lights", lights, (0, 0))
                result.same(f"{place}: number", column["good"], "–")
                result.same(f"{place}: table", row[2:], ["not shown"] * 3)
                result.same(f"{place}: sentence", column["sentence"], "Too few attempts to show.")
                spoken = f"{label}: fewer than "
                result.same(f"{place}: spoken label", column["spoken"][: len(spoken)], spoken)
                continue

            seen.add(key)
            attempts, successes, low, high = published[key]
            count = f"{attempts:,}"
            good = column["good"]
            result.same(f"{place}: lights", lights, (int(good), 100 - int(good)))
            result.share(f"{place}: number", f"{good}%", successes, attempts)
            result.same(f"{place}: attempts", column["attempts"], count)
            spoken = f"{label}: {good} of 100 good, {count} attempts"
            result.same(f"{place}: spoken label", column["spoken"], spoken)

            sentence = f"{good} of 100 third {LIFT_WORDS[lift]} were good {words}"
            result.same(f"{place}: sentence", column["sentence"], sentence)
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
    check_story(page, connection, result)
    for second in jumps:
        page.select_option("#second", second)
        result.same(f"Old labels, {second}", page.evaluate(READ_OLD_LABELS), [])


def check_story(page: Page, connection: duckdb.DuckDBPyConnection, result: Comparison) -> None:
    """Scroll through the story for each lift, count its lights and compare every sentence."""
    everybody = {}
    for lift, second, jump, attempts, successes in connection.execute(
        "select lift, second_attempt, jump_bin, attempts, successes "
        "from mart_third_attempt_success where sex = 'All' and weight_class = 'All' "
        "and equipment = 'All' order by bin_order"
    ).fetchall():
        everybody.setdefault((lift, second), {})[jump] = (attempts, successes)
    bins = dict(
        connection.execute("select second_attempt, count(*) from jump_bins group by 1").fetchall()
    )
    in_file = dict(
        connection.execute(
            "select status, sum(lifts)::bigint from mart_exclusions group by 1"
        ).fetchall()
    )
    usable = dict(
        connection.execute(
            "select lift, lifts from mart_exclusions where status = 'usable'"
        ).fetchall()
    )

    for lift, many in LIFT_WORDS.items():
        page.click(f"#story-lifts label:has([value={lift}])")
        groups = {second: everybody.get((lift, second), {}) for second in bins}
        if any(len(groups[second]) < bins[second] for second in bins):
            # Without one of its groups the story would not be about everybody.
            for width in (1440, 320):
                page.set_viewport_size({"width": width, "height": 700})
                heading = page.locator("#story h2:visible").all_text_contents()
                result.same(f"Story, {lift}: hidden", heading, ["Too few attempts to show."])
                lights = page.locator("#field").is_visible()
                result.same(f"Story, {lift}: no lights at {width} px", lights, False)
            continue

        steps = {}
        for name in STORY_STEPS:
            page.locator(f"[data-step={name}] h2").evaluate(
                "h2 => scrollTo(0, h2.getBoundingClientRect().top + scrollY - innerHeight * 0.6)"
            )
            page.wait_for_selector(f"#field[data-step={name}]")
            steps[name] = page.evaluate(READ_STEP, name)

        def words(name: str, heading: str, text: str, captions: list[str]) -> None:
            step = steps[name]  # noqa: B023
            shown = [step["heading"].replace("\xa0", " "), step["text"], step["captions"]]
            result.same(f"Story, {lift}, {name}", shown, [heading, text, captions])  # noqa: B023

        made, missed = (
            [sum(numbers) for numbers in zip(*groups[second].values(), strict=True)]
            for second in ("made", "missed")
        )
        result.same(f"Story, {lift}: all usable lifts", made[0] + missed[0], usable[lift])

        [[good, bad, *others]] = steps["seconds"]["piles"]
        result.same(f"Story, {lift}: 100 seconds", [good + bad, *others], [100, 0, 0])
        result.lights(f"Story, {lift}: good seconds", good, made[0], usable[lift])
        words(
            "seconds",
            f"Take 100 {many} on the second attempt. {good} are good, {bad} are missed.",
            "Every light is one lift with a known second and third attempt. "
            f"All {usable[lift]:,} such {many} in the file are scaled down to 100.",
            ["100 second attempts"],
        )

        rates, thirds = [], []
        for pile, second, seconds in zip(
            steps["thirds"]["piles"], (made, missed), (good, bad), strict=True
        ):
            result.same(f"Story, {lift}: lights after a second", sum(pile), seconds)
            thirds.append(pile[0])
            rates.append(steps["thirds"]["captions"][2 * len(rates)])
            result.share(f"Story, {lift}: rate after a second", rates[-1], second[1], second[0])
            exact = seconds * second[1] / second[0]
            result.lights(f"Story, {lift}: good thirds", pile[0], exact, 100)
        words(
            "thirds",
            f"Then the third: {rates[0][:-1]} of 100 are good after a made second, "
            f"{rates[1][:-1]} after a miss.",
            f"Of the {good} good seconds, {thirds[0]} were followed by a good third. "
            f"Of the {bad} misses, {thirds[1]} were. This compares two groups of lifts. "
            "It does not say that the miss made the difference.",
            [rates[0], "after a made second", rates[1], "after a miss"],
        )

        choices = list(groups["missed"].values())
        largest = max(range(3), key=lambda i: choices[i][0])  # noqa: B023
        sizes = [sum(pile) for pile in steps["choice"]["piles"]]
        result.same(f"Story, {lift}: 100 misses", sum(sizes), 100)
        for i, (attempts, _) in enumerate(choices):
            pile = steps["choice"]["piles"][i]
            result.same(f"Story, {lift}: choice {i} is open", pile, [0, 0, sizes[i], 0])
            # The largest pile takes the rounding of the other two.
            if i != largest:
                result.lights(f"Story, {lift}: choice {i}", sizes[i], attempts, missed[0])
        jump = list(groups["missed"])[largest]
        words(
            "choice",
            f"Now 100 missed seconds. {sizes[largest]} times the lifter "
            + (
                "takes the same weight again."
                if largest == 0
                else f"chooses {JUMP_WORDS[jump][0]}."
            ),
            f"{sizes[0]} times it is the same weight, {sizes[1]} times about 2.5 or 5 kg more, "
            f"and {sizes[2]} times more than that. The rules do not allow less weight.",
            [
                str(sizes[0]),
                "same again",
                str(sizes[1]),
                "+2.5 or 5 kg",
                str(sizes[2]),
                "over +5 kg",
            ],
        )

        rates = steps["results"]["captions"][::2]
        for i, (attempts, successes) in enumerate(choices):
            white, red, *others = steps["results"]["piles"][i]
            result.same(f"Story, {lift}: result {i}", [white + red, *others], [sizes[i], 0, 0])
            result.share(f"Story, {lift}: rate {i}", rates[i], successes, attempts)
            exact = sizes[i] * successes / attempts
            result.lights(f"Story, {lift}: good lights {i}", white, exact, 100)
        captions = [rates[0], "same again", rates[1], "+2.5 or 5 kg", rates[2], "over +5 kg"]
        words(
            "results",
            f"With the same weight, {rates[0][:-1]} of 100 were good. "
            f"With about 2.5 or 5 kg more, {rates[1][:-1]}.",
            f"That is {choices[0][0]:,} third {many} with the missed weight again, and "
            f"{choices[1][0]:,} with about 2.5 or 5 kg more. With over 5 kg more it was "
            f"{rates[2][:-1]} of 100, from {choices[2][0]:,}.",
            captions,
        )
        # The same lights stay on next to the words that keep them from being read as advice.
        result.same(f"Story, {lift}: why", steps["why"]["piles"], steps["results"]["piles"])
        result.same(f"Story, {lift}: why", steps["why"]["captions"], captions)
        limits = "This is what happened, and not a reason to add weight."
        result.same(f"Story, {lift}: limits", steps["why"]["text"].endswith(limits), True)

        [[white, red, unknown, ruled_out]] = steps["file"]["piles"]
        lifts = sum(in_file.values())
        result.same(f"Story, {lift}: 100 lifts", white + red + unknown + ruled_out, 100)
        result.lights(f"Story, {lift}: used", white + red, in_file["usable"], lifts)
        not_reported = in_file.get("attempts not reported", 0)
        result.lights(f"Story, {lift}: not reported", unknown, not_reported, lifts)
        attempts, successes = map(
            sum,
            zip(*(group for jumps in everybody.values() for group in jumps.values()), strict=True),
        )
        exact = (white + red) * successes / attempts
        result.lights(f"Story, {lift}: good lights in the file", white, exact, 100)
        words(
            "file",
            f"And {unknown} of 100 lifts have no attempts on record.",
            f"Only {white + red} of 100 lifts in the file can be used on this page. "
            f"{ruled_out} more were left out by a rule. They are grey here.",
            ["100 lifts of all kinds from the file"],
        )


def check_data_quality(
    page: Page, connection: duckdb.DuckDBPyConnection, result: Comparison
) -> None:
    def table(name: str) -> list[list[str]]:
        return page.locator(f"#{name} tr").evaluate_all(READ_TABLE)

    def compare(place: str, name: str, query: str, lit_is_shown: bool = True) -> dict:
        """The query returns the name, the count shown, and the two parts of the share."""
        shown = page.locator(f"#{name} li").evaluate_all(READ_LIST)
        expected = {str(row[0]): row[1:] for row in connection.execute(query).fetchall()}
        result.same(f"{place}: rows", sorted(row["name"] for row in shown), sorted(expected))
        for row in shown:
            number, part, whole = expected[row["name"]]
            result.same(f"{place}, {row['name']}", row["count"], f"{number:,}")
            result.share(f"{place}, {row['name']}", row["share"], part, whole)
            if row["lights"]:
                lit, unlit = row["lights"]
                result.same(f"{place}, {row['name']}: lights", lit + unlit, 100)
                lit_part = part if lit_is_shown else whole - part
                result.lights(f"{place}, {row['name']}: lights", lit, lit_part, whole)
        return {row["name"]: row for row in shown}

    def number(id: str, pattern: str) -> list[str]:
        """The numbers in a sentence. The rest of it has to match the pattern exactly."""
        text = page.locator(f"#{id}").text_content()
        found = re.fullmatch(pattern, text)
        result.same(f"#{id} says {text!r}", bool(found), True)
        return list(found.groups()) if found else []

    lifts = dict(
        connection.execute(
            "select status, sum(lifts)::bigint from mart_exclusions group by status"
        ).fetchall()
    )
    all_lifts = sum(lifts.values())
    reasons = compare(
        "Lifts used",
        "exclusions",
        "select status, sum(lifts)::bigint, sum(lifts)::bigint, "
        "(select sum(lifts)::bigint from mart_exclusions) from mart_exclusions group by status",
    )
    kinds = {"usable": "white", "attempts not reported": "off"}
    for name, row in reasons.items():
        result.same(f"Lifts used, {name}: light", row["kind"], kinds.get(name, "rule"))
    white, off, rule = (
        page.locator(f"#used-lights circle.{kind}").count() for kind in ("white", "off", "rule")
    )
    result.same("Lights of the used lifts", white + off + rule, 100)
    result.lights("Lights of the used lifts", white, lifts["usable"], all_lifts)
    result.lights("Lights without attempts", off, lifts.get("attempts not reported", 0), all_lifts)
    shown = number("used-sentence", r"(\d+) of 100 lifts in the file can be used\.")
    result.same("Used lifts in words", shown, [str(white)])

    compare(
        "Missing values",
        "missing-values",
        "select replace(column_name, '_', ' '), missing_rows, missing_rows, total_rows "
        "from mart_missing_values",
        lit_is_shown=False,
    )
    [shown, column] = number("missing-sentence", r"(\d+) of 100 results have no (.+)\.")
    share, most = connection.execute(
        "select missing_share, (select max(missing_share) from mart_missing_values) "
        "from mart_missing_values where replace(column_name, '_', ' ') = ?",
        [column],
    ).fetchone()
    result.same("The column with the most missing values", share, most)
    result.share("The column with the most missing values", f"{shown}%", share)

    check_years(page, connection, result)
    coverage = (
        "sum(lifts)::bigint, sum(lifts_with_attempts)::bigint, sum(lifts)::bigint "
        "from mart_attempt_coverage"
    )
    if page.locator("#show-all").is_visible():
        page.click("#show-all")
    years = connection.execute("select distinct meet_year from mart_attempt_coverage").fetchall()
    for year in ["All", *(str(row[0]) for row in years)]:
        page.select_option("#year", year)
        where = "" if year == "All" else f"where meet_year = {year}"
        compare(
            f"Coverage by federation, {year}",
            "federations",
            f"select federation, {coverage} {where} group by federation",
        )
    [name, shown] = number(
        "federation-sentence",
        r"(.+) has the most lifts in the file\. (\d+) of 100 have attempts on record\.",
    )
    total, reported, most = connection.execute(
        "with totals as (select federation, sum(lifts)::bigint as lifts, "
        "sum(lifts_with_attempts)::bigint as reported from mart_attempt_coverage group by 1) "
        "select lifts, reported, (select max(lifts) from totals) from totals where federation = ?",
        [name],
    ).fetchone()
    result.same("The largest federation", total, most)
    result.share("The largest federation", f"{shown}%", reported, total)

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
    result.same("Lights of the checks", page.locator("#check-lights .white").count(), tests)
    check_releases(page, connection, result)


def check_years(page: Page, connection: duckdb.DuckDBPyConnection, result: Comparison) -> None:
    """The wall of years, for all federations together and for each one."""
    coverage = {"": {}}
    release_year = connection.execute(
        "select year(release_date) from mart_release_comparison"
    ).fetchone()[0]
    for federation, year, lifts, reported in connection.execute(
        "select federation, meet_year, lifts, lifts_with_attempts from mart_attempt_coverage"
    ).fetchall():
        coverage.setdefault(federation, {})
        if year >= 2000:
            coverage[federation][year] = (reported, lifts)
            before = coverage[""].get(year, (0, 0))
            coverage[""][year] = (before[0] + reported, before[1] + lifts)

    everybody = {}
    # All federations come first, because the lines on the other walls mark their shares.
    for name, view in zip(coverage, page.evaluate(READ_YEARS, list(coverage)), strict=True):
        years = coverage[name]
        place = f"Years of {name or 'all federations'}"
        table = {row[0]: row[1:] for row in view["table"]}
        result.same(f"{place}: table", list(table), [str(year) for year in sorted(years)])
        last = max(coverage[""], default=2000)
        columns = [column["year"] for column in view["columns"]]
        result.same(f"{place}: columns", columns, [str(year) for year in range(2000, last + 1)])
        for column in view["columns"]:
            year, white = int(column["year"]), column["white"]
            if year not in years:
                shown = (column["number"], white, column["line"])
                result.same(f"{place}, {year}: empty", shown, ("–", 0, None))
                continue
            reported, lifts = years[year]
            result.same(f"{place}, {year}: number", column["number"], str(white))
            result.lights(f"{place}, {year}: lights", white, reported, lifts)
            result.same(f"{place}, {year}: lifts", table[str(year)][0], f"{lifts:,}")
            result.share(f"{place}, {year}: share", table[str(year)][1], reported, lifts)
            if not name:
                everybody[year] = white
            line = everybody[year] if name else None
            result.same(f"{place}, {year}: line", column["line"], line)

        lifts_of = f"{name} lifts" if name else "lifts"
        if not years:
            expected = f"The file has no {lifts_of} since 2000."
            result.same(f"{place}: sentence", view["sentence"], expected)
            continue
        first, last = min(years), max(years)
        when = f"so far in {last}" if last == release_year else f"in {last}"
        numbers = {int(column["year"]): column["number"] for column in view["columns"]}
        expected = f"{numbers[last]} of 100 {lifts_of} {when} have attempts on record."
        if first != last:
            expected += f" In {first} it was {numbers[first]}."
        result.same(f"{place}: sentence", view["sentence"], expected)
        reported, lifts = years[last]
        start = f"{reported:,} of {lifts:,} lifts {when}."
        result.same(f"{place}: detail", view["detail"].startswith(start), True)


def check_releases(page: Page, connection: duckdb.DuckDBPyConnection, result: Comparison) -> None:
    cursor = connection.execute("select * from mart_release_comparison")
    names = [column[0] for column in cursor.description]
    release = dict(zip(names, cursor.fetchone(), strict=True))
    text = page.locator("#releases").inner_text()
    date = release["release_date"]
    for part in (
        f"release of {date.day} {date:%B %Y}",
        f"revision {release['revision']} and {release['row_count']:,} results",
        f"another result: {release['results_sharing_a_key']:,} in this release",
        "the counts are estimates",
    ):
        result.same(f"Release text '{part}'", part in text, True)

    expected = []
    if release["previous_release_id"]:
        result.same("Previous release", release["previous_release_id"] in text, True)
        start = f"About {release['added']:,} results are new"
        result.same("New results in words", start in text, True)
        kinds = ("added", "changed", "removed", "unchanged")
        expected = [[kind, f"{release[kind]:,}"] for kind in kinds]
    else:
        result.same("No comparison", "This release is a starting point" in text, True)
    result.same("Changes", page.locator("#changes > div").evaluate_all(READ_TABLE), expected)


def check_old_address(page: Page, _, result: Comparison) -> None:
    """The release changes had their own page before. Its address still leads to them."""
    page.wait_for_url("**/data-quality/#releases")
    page.wait_for_function("document.getElementById('release').textContent !== ''")
    result.same("Old address of the releases", page.locator("#releases").is_visible(), True)


def check_width(page: Page, path: str, result: Comparison) -> None:
    for lift in page.locator(".lifts label").all() or [None]:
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
        "releases/": check_old_address,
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
