// What the results are built from, what is missing, and what changed since the last release.

import { count, day, element, load, percent, svgElement, tableRow } from "../format.js";

const FIRST_YEAR = 2000;
const ROWS_AT_FIRST = 12;
const LIGHTS = 100;
const PER_ROW = 4;
const ROWS = LIGHTS / PER_ROW;
const LEVEL = 0.2; // how thick the line for all federations is

const find = (id) => document.getElementById(id);
const [data, release] = await Promise.all([load("../data/data-quality.json"), load("../data/releases.json")]);
const sum = (values) => values.reduce((a, b) => a + b, 0);
const inHundred = (share) => Math.round(share * LIGHTS);

// ---------- One line of a list: a name, 100 lights in two rows, the share and the count

// Dots drawn as dashed lines, because a list can have hundreds of rows.
function strip(white) {
  const svg = svgElement("svg", { class: "strip", viewBox: "0 0 50 2", "aria-hidden": "true" });
  for (const row of [0, 1]) {
    const end = Math.ceil((white - row) / 2);
    const line = (kind, x1, x2) => svg.append(svgElement("line", { class: kind, x1, x2, y1: row + 0.5, y2: row + 0.5 }));
    // The last dot of a dashed line needs a line that is a little longer.
    if (end < 50) line("rest", end + 0.5, 49.51);
    if (end > 0) {
      line("edge", 0.5, end - 0.49);
      line("lit", 0.5, end - 0.49);
    }
  }
  return svg;
}

function shareRow(name, lights, share, note) {
  const row = element("li");
  row.append(name, lights, element("strong", share), element("span", note));
  return row;
}

// ---------- Who reports attempts, year by year

// Adds up the lifts and the lifts with attempts for each value of keyOf(federation, year).
function coverageBy(keyOf) {
  const totals = new Map();
  for (const [federation, years] of Object.entries(data.coverage)) {
    for (const [year, lifts, withAttempts] of years) {
      const key = keyOf(federation, year);
      if (key === null) continue;
      const total = totals.get(key) ?? { key, lifts: 0, withAttempts: 0 };
      total.lifts += lifts;
      total.withAttempts += withAttempts;
      totals.set(key, total);
    }
  }
  return [...totals.values()];
}

const share = ({ lifts, withAttempts }) => withAttempts / lifts;
const bySize = (a, b) => b.lifts - a.lifts || a.key.localeCompare(b.key);
const allYears = coverageBy((_, year) => year).sort((a, b) => a.key - b.key);
const federations = coverageBy((federation) => federation).sort(bySize);
const lastYear = Math.max(FIRST_YEAR, allYears.at(-1).key);
const releaseYear = Number(release.release_date.slice(0, 4));

const yearColumns = [];
for (let year = FIRST_YEAR; year <= lastYear; year++) {
  // Phones have room for every fifth year and the last one.
  const box = element("div", "", { class: year % 5 && year !== lastYear ? "minor" : "" });
  const svg = svgElement("svg", { viewBox: `0 0 ${PER_ROW} ${ROWS}`, "aria-hidden": "true" });
  const level = svgElement("rect", { class: "level", x: -0.3, width: PER_ROW + 0.6, height: LEVEL });
  const lights = Array.from({ length: LIGHTS }, (_, i) =>
    svgElement("circle", { cx: (i % PER_ROW) + 0.5, cy: ROWS - Math.floor(i / PER_ROW) - 0.5, r: 0.43 }));
  svg.append(...lights, level);
  const number = element("strong");
  box.append(svg, number, element("span", year));
  yearColumns.push({ year, box, level, lights, number });
}
find("year-wall").append(...yearColumns.map(({ box }) => box));

function drawYears(federation) {
  const rows = federation
    ? data.coverage[federation].map(([key, lifts, withAttempts]) => ({ key, lifts, withAttempts }))
    : allYears;
  const recent = rows.filter(({ key }) => key >= FIRST_YEAR).sort((a, b) => a.key - b.key);
  for (const { year, box, level, lights, number } of yearColumns) {
    const row = recent.find(({ key }) => key === year);
    const white = row ? inHundred(share(row)) : 0;
    box.classList.toggle("empty", !row);
    lights.forEach((light, i) => light.setAttribute("class", i < white ? "white" : "off"));
    number.textContent = row ? white : "–";

    const everybody = federation && row && allYears.find(({ key }) => key === year);
    level.classList.toggle("on", Boolean(everybody));
    if (everybody) level.setAttribute("y", ROWS - inHundred(share(everybody)) / PER_ROW - LEVEL / 2);
  }

  const name = federation ? `${federation} ` : "";
  find("years").replaceChildren(...recent.map((row) => tableRow([row.key, count(row.lifts), percent(share(row), 0)])));
  find("years-caption").textContent = federation ? `${federation}, since ${FIRST_YEAR}.` : `All federations together, since ${FIRST_YEAR}.`;
  find("year-note").textContent = federation ? "Lines: all federations together." : "";
  if (!recent.length) {
    find("year-sentence").textContent = `The file has no ${name}lifts since ${FIRST_YEAR}.`;
    find("year-detail").textContent = "Choose another federation.";
    return;
  }
  const [first, last] = [recent[0], recent.at(-1)];
  // The year of the release is not over yet.
  const when = last.key === releaseYear ? `so far in ${last.key}` : `in ${last.key}`;
  find("year-sentence").textContent =
    `${inHundred(share(last))} of 100 ${name}lifts ${when} have attempts on record.` +
    (first === last ? "" : ` In ${first.key} it was ${inHundred(share(first))}.`);
  find("year-detail").textContent =
    `${count(last.withAttempts)} of ${count(last.lifts)} lifts ${when}. ` +
    "A lift without attempts cannot be counted on the main page.";
}

const chosen = () => {
  const typed = find("federation").value.trim().toLowerCase();
  return federations.find(({ key }) => key.toLowerCase() === typed)?.key ?? null;
};
let onWall = null;
function chooseFederation() {
  if (chosen() === onWall) return;
  onWall = chosen();
  drawYears(onWall);
}
find("federation-names").append(...federations.map(({ key }) => element("option", "", { value: key })));
find("federation-form").addEventListener("input", chooseFederation);
find("federation-form").addEventListener("submit", (event) => event.preventDefault());

// ---------- Every federation

const largest = federations[0];
find("federation-sentence").textContent =
  `${largest.key} has the most lifts in the file. ${inHundred(share(largest))} of 100 have attempts on record.`;

let showAll = false;

function drawFederations() {
  const year = find("year").value;
  const search = find("search").value.trim().toLowerCase();
  const found = coverageBy((federation, y) => (year === "All" || year === String(y) ? federation : null))
    .filter(({ key }) => key.toLowerCase().includes(search))
    .sort(bySize);
  const visible = showAll ? found : found.slice(0, ROWS_AT_FIRST);
  find("federations").replaceChildren(...visible.map((row) =>
    shareRow(
      element("button", row.key, { type: "button" }),
      strip(inHundred(share(row))),
      percent(share(row), 0),
      `of ${count(row.lifts)} lifts`,
    )));
  find("federation-count").textContent = found.length
    ? `Showing ${count(visible.length)} of ${count(found.length)} federations, largest first.`
    : "No federation has that name in this year.";
  find("show-all").hidden = visible.length === found.length;
}

for (const { key } of allYears.toReversed()) find("year").append(element("option", key, { value: key }));
find("federation-filters").addEventListener("input", drawFederations);
find("federation-filters").addEventListener("submit", (event) => event.preventDefault());
find("show-all").addEventListener("click", () => {
  showAll = true;
  drawFederations();
});
find("federations").addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (!button) return;
  find("federation").value = button.textContent;
  chooseFederation();
  find("reported").scrollIntoView();
  find("federation").focus({ preventScroll: true });
});

// The browser may restore old choices after a reload. Start from the same view every time.
find("federation-form").reset();
find("federation-filters").reset();
drawYears(null);
drawFederations();

// ---------- Which lifts are used

const allLifts = sum(data.exclusions.map(({ lifts }) => lifts));
const liftsWith = (wanted) => data.exclusions.find(({ status }) => status === wanted)?.lifts ?? 0;
const usable = inHundred(liftsWith("usable") / allLifts);
const unknown = inHundred(liftsWith("attempts not reported") / allLifts);
find("used-sentence").textContent = `${usable} of 100 lifts in the file can be used.`;
for (let i = 0; i < LIGHTS; i++) {
  // Column by column, so that the used ones stand together on the left.
  const place = { cx: Math.floor(i / 4) + 0.5, cy: 3.5 - (i % 4), r: 0.43 };
  const kind = i < usable ? "white" : i < LIGHTS - unknown ? "rule" : "off";
  find("used-lights").append(svgElement("circle", { class: kind, ...place }));
}
// One light in front of each reason shows its colour in the picture above.
find("exclusions").replaceChildren(...data.exclusions.map(({ status, lifts }) => {
  const kind = { usable: "white", "attempts not reported": "off" }[status] ?? "rule";
  const light = svgElement("svg", { viewBox: "0 0 1 1", "aria-hidden": "true" });
  light.append(svgElement("circle", { class: kind, cx: 0.5, cy: 0.5, r: 0.43 }));
  return shareRow(element("b", status), light, percent(lifts / allLifts, 2), `${count(lifts)} lifts`);
}));

const { all_groups, shown_groups, all_attempts, shown_attempts } = data.group_sizes;
find("group-sizes").textContent =
  `At the most detailed filter level there are ${count(all_groups)} groups. The page shows the ` +
  `${count(shown_groups)} groups that are large enough. They hold ` +
  `${percent(shown_attempts / all_attempts)} of the attempts at that level.`;

// ---------- Missing values and checks

const missing = data.missing_values.map(({ column_name, total_rows, missing_rows }) => ({
  name: column_name.replaceAll("_", " "), rows: missing_rows, share: missing_rows / total_rows,
}));
const mostMissing = missing.reduce((a, b) => (b.share > a.share ? b : a));
find("missing-sentence").textContent = `${inHundred(mostMissing.share)} of 100 results have no ${mostMissing.name}.`;
find("missing-values").replaceChildren(
  ...missing.map(({ name, rows, share: empty }) =>
    shareRow(element("b", name), strip(inHundred(1 - empty)), percent(empty), `${count(rows)} rows`)),
);

const passed = data.tests.filter(({ status }) => status === "pass").length;
find("check-count").textContent = `This release passed ${passed} of ${data.tests.length} automatic checks.`;
find("check-lights").append(
  ...data.tests.map(({ status }) => element("i", "", { class: status === "pass" ? "white" : "red" })),
);
find("checks").replaceChildren(
  ...data.tests.map(({ test_name, test_type, status }) => tableRow([test_name, test_type, status])),
);

// ---------- Release changes

const file =
  "OpenPowerlifting publishes a new file every week. This site uses the release of " +
  `${day(release.release_date)}. It has revision ${release.revision} and ${count(release.row_count)} results.`;
if (release.previous_release_id) {
  find("release-sentence").textContent = `About ${count(release.added)} results are new since the last release.`;
  find("release").textContent = `${file} Compared with release ${release.previous_release_id}:`;
  find("changes").append(...["added", "changed", "removed", "unchanged"].map((change) => {
    const box = element("div");
    box.append(element("dt", change), element("dd", count(release[change])));
    return box;
  }));
  find("changes").hidden = false;
} else {
  find("release-sentence").textContent = "This release is a starting point.";
  find("release").textContent =
    `${file} It is not compared with an earlier one. ` +
    "The counts of added, changed and removed results will appear after the next release.";
}
find("shared-keys").textContent =
  `Some results share their key with another result: ${count(release.results_sharing_a_key)} in this release. ` +
  "Their totals are right, but a change may be paired with the wrong one of them.";

// The page was still empty when the browser looked for the place in the link.
document.getElementById(location.hash.slice(1))?.scrollIntoView();
