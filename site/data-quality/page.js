import { count, element, load, percent, tableRow } from "../format.js";

const FIRST_YEAR = 2000;
const ROWS_AT_FIRST = 15;

const find = (id) => document.getElementById(id);
const data = await load("../data/data-quality.json");
const sum = (values) => values.reduce((a, b) => a + b, 0);

// ---------- Which lifts are used

const allLifts = sum(data.exclusions.map(({ lifts }) => lifts));
find("exclusions").replaceChildren(
  ...data.exclusions.map(({ status, lifts }) => tableRow([status, count(lifts), percent(lifts / allLifts, 2)])),
);

const { all_groups, shown_groups, all_attempts, shown_attempts } = data.group_sizes;
find("group-sizes").textContent =
  `At the most detailed filter level there are ${count(all_groups)} groups. The page shows the ` +
  `${count(shown_groups)} groups that are large enough. They hold ` +
  `${percent(shown_attempts / all_attempts)} of the attempts at that level.`;

// ---------- Who reports attempts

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

const coverageRow = ({ key, lifts, withAttempts }) =>
  tableRow([key, count(lifts), percent(withAttempts / lifts, 0)]);

function drawYears() {
  const years = coverageBy((_, year) => year).sort((a, b) => a.key - b.key);
  const recent = years.filter(({ key }) => key >= FIRST_YEAR);
  find("years").replaceChildren(...recent.map(coverageRow));

  const lastYear = recent.at(-1).key;
  const x = (year) => 80 + ((year - FIRST_YEAR) / Math.max(lastYear - FIRST_YEAR, 1)) * 528;
  const y = (share) => 220 - share * 200;
  const chart = find("year-chart");
  const add = (tag, attributes, text = "") => {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
    node.textContent = text;
    chart.append(node);
  };
  for (const share of [0, 0.5, 1]) {
    add("line", { class: "grid", x1: 80, x2: 608, y1: y(share), y2: y(share) });
    add("text", { x: 70, y: y(share) + 5, "text-anchor": "end" }, percent(share, 0));
  }
  for (let year = FIRST_YEAR; year <= lastYear; year += 5) {
    // Phones have room for every second label only.
    add("text", { class: year % 10 ? "minor" : "", x: x(year), y: 252, "text-anchor": "middle" }, year);
  }
  add("polyline", {
    class: "line",
    points: recent.map(({ key, lifts, withAttempts }) => `${x(key)},${y(withAttempts / lifts)}`).join(" "),
  });

  for (const { key } of years.reverse()) find("year").append(element("option", key, { value: key }));
}

let showAll = false;

function drawFederations() {
  const chosen = find("year").value;
  const search = find("search").value.trim().toLowerCase();
  const found = coverageBy((federation, year) => (chosen === "All" || chosen === String(year) ? federation : null))
    .filter(({ key }) => key.toLowerCase().includes(search))
    .sort((a, b) => b.lifts - a.lifts || a.key.localeCompare(b.key));
  const visible = showAll ? found : found.slice(0, ROWS_AT_FIRST);
  find("federations").replaceChildren(...visible.map(coverageRow));
  find("federation-count").textContent = found.length
    ? `Showing ${count(visible.length)} of ${count(found.length)} federations, largest first.`
    : "No federation has that name in this year.";
  find("show-all").hidden = visible.length === found.length;
}

find("federation-filters").addEventListener("input", drawFederations);
find("federation-filters").addEventListener("submit", (event) => event.preventDefault());
find("show-all").addEventListener("click", () => {
  showAll = true;
  drawFederations();
});

drawYears();
find("federation-filters").reset();
drawFederations();

// ---------- Missing values and checks

find("missing-values").replaceChildren(
  ...data.missing_values.map(({ column_name, total_rows, missing_rows }) =>
    tableRow([column_name.replaceAll("_", " "), count(missing_rows), percent(missing_rows / total_rows)]),
  ),
);

const passed = data.tests.filter(({ status }) => status === "pass").length;
find("check-count").textContent =
  `This release passed ${passed} of ${data.tests.length} automatic checks. ` +
  "A new release is published only when every check passes.";
find("checks").replaceChildren(
  ...data.tests.map(({ test_name, test_type, status }) => tableRow([test_name, test_type, status])),
);
