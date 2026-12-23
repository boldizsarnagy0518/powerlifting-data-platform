// The wall of lights: 100 lights per jump size, for the chosen group of lifters.

import { count, day, element, load, percent, tableRow } from "./format.js";

const LIFTS = { squat: "squats", bench: "bench presses", deadlift: "deadlifts" };
const LIGHTS = 100;
const LIGHTS_PER_ROW = 4;
const ROWS = LIGHTS / LIGHTS_PER_ROW;
const DISCS = [10, 5, 2.5, 1.25];
const SVG = "http://www.w3.org/2000/svg";

const find = (id) => document.getElementById(id);
const data = await load("data/third-attempts.json");

const view = { lift: "squat", second: "made", sex: "All", weightClass: "All", equipment: "All", jump: null };
let shown = null; // what the wall shows now, for the chalk marks of the next change

// ---------- Words

const inHundred = (group) => Math.round((group.successes / group.attempts) * LIGHTS);

// ">2.5 to 5 kg" becomes ">2.5–5". The ">" stays, because a jump of 2.5 kg is in the group below.
const shortJump = (jump) => jump.replace(" kg", "").replace(/(\d) to /, "$1–");

function afterJump(jump) {
  if (view.second === "made") {
    const words = jump.replace(/>(.+) to /, "more than $1 and up to ").replace("over", "more than");
    return `after adding ${words}`;
  }
  if (jump === "same weight") return "when the missed weight was repeated";
  return `after a miss and ${jump}`;
}

function lifters() {
  const sex = { All: "everybody", M: "men", F: "women" }[view.sex];
  const weight = view.weightClass === "All" ? "" : `, ${view.weightClass} kg class`;
  const equipment = find("equipment").selectedOptions[0].textContent;
  return `${sex}${weight}${equipment === "all" ? "" : `, ${equipment}`}`;
}

// ---------- Data

// One entry per jump size. Groups that are too small are not in the file, so they are hidden.
function currentGroups() {
  const key = [view.lift, view.sex, view.weightClass, view.equipment, view.second].join("|");
  const saved = data.groups[key] ?? {};
  return data.jumps[view.second].map((jump) => {
    if (!saved[jump]) return { jump, hidden: true };
    const [attempts, successes, low, high] = saved[jump];
    return { jump, attempts, successes, low, high };
  });
}

function mostCommonJump(groups) {
  return groups.reduce((a, b) => ((b.attempts ?? 0) > (a.attempts ?? 0) ? b : a)).jump;
}

// The discs on each side of the bar for the largest jump in the column. An open-ended
// column shows the first jump over its limit.
function discs(jump) {
  if (jump === "same weight") return [];
  const limit = Number(jump.match(/[\d.]+/g).at(-1));
  let side = (jump.startsWith("over") ? limit + 2.5 : limit) / 2;
  const loaded = [];
  for (const disc of DISCS) {
    while (side >= disc) {
      loaded.push(disc);
      side -= disc;
    }
  }
  return loaded;
}

// ---------- Drawing

function svgElement(tag, attributes) {
  const node = document.createElementNS(SVG, tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  return node;
}

function buildColumn(jump) {
  const label = element("label", "", { class: "column" });
  const input = element("input", "", { type: "radio", name: "jump", value: jump });

  const lights = svgElement("svg", { class: "lights", viewBox: `0 0 ${LIGHTS_PER_ROW} ${ROWS}`, "aria-hidden": "true" });
  lights.append(svgElement("line", { class: "chalk", x1: -0.3, x2: LIGHTS_PER_ROW + 0.3 }));
  for (let i = 0; i < LIGHTS; i++) {
    // Fill from the bottom, row by row. People read ordered lights better than scattered ones.
    const cx = (i % LIGHTS_PER_ROW) + 0.5;
    const cy = ROWS - Math.floor(i / LIGHTS_PER_ROW) - 0.5;
    lights.append(svgElement("circle", { cx, cy, r: 0.43 }));
  }

  const bar = element("span", "", { class: "bar", "aria-hidden": "true" });
  for (const disc of discs(jump)) bar.append(element("i", "", { "data-disc": disc }));

  label.append(
    input,
    lights,
    bar,
    element("span", "", { class: "good" }),
    element("span", shortJump(jump), { class: "jump" }),
    element("span", "", { class: "attempts" }),
  );
  return label;
}

function buildWall() {
  const wall = find("wall");
  wall.querySelectorAll(".column").forEach((column) => column.remove());
  wall.querySelector(".key").before(...data.jumps[view.second].map(buildColumn));
  wall.style.setProperty("--columns", data.jumps[view.second].length);
  wall.dataset.second = view.second;
}

function drawWall(groups) {
  const marks = shown?.second === view.second && shown.lifters + shown.lift !== lifters() + view.lift;
  groups.forEach((group, i) => {
    const column = document.querySelectorAll(".column")[i];
    const good = group.hidden ? 0 : inHundred(group);
    column.querySelectorAll("circle").forEach((light, n) => {
      light.setAttribute("class", group.hidden ? "off" : n < good ? "white" : "red");
    });

    const before = marks ? shown.groups[i] : { hidden: true };
    const chalk = column.querySelector(".chalk");
    chalk.classList.toggle("on", !before.hidden);
    if (!before.hidden) {
      const y = ROWS - inHundred(before) / LIGHTS_PER_ROW;
      chalk.setAttribute("y1", y);
      chalk.setAttribute("y2", y);
    }

    column.querySelector(".good").textContent = group.hidden ? "–" : good;
    column.querySelector(".attempts").textContent = group.hidden
      ? `under ${data.min_group_size}`
      : count(group.attempts);
    column.querySelector("input").setAttribute(
      "aria-label",
      group.hidden
        ? `${group.jump}: fewer than ${data.min_group_size} attempts, not shown`
        : `${group.jump}: ${good} of 100 good, ${count(group.attempts)} attempts`,
    );
  });

  find("chalk-note").textContent = marks
    ? `Lines: your previous choice, ${LIFTS[shown.lift]} by ${shown.lifters}.`
    : "";
}

function writeResult(groups) {
  const group = groups.find(({ jump }) => jump === view.jump);
  const thirds = `third ${LIFTS[view.lift]}`;
  if (groups.every(({ hidden }) => hidden)) {
    find("sentence").textContent = "Too few attempts to show.";
    find("detail").textContent =
      `Every column has fewer than ${data.min_group_size} ${thirds} by ${lifters()}. Choose a wider group.`;
  } else if (group.hidden) {
    find("sentence").textContent = "Too few attempts to show.";
    find("detail").textContent =
      `Fewer than ${data.min_group_size} ${thirds} by ${lifters()} ${afterJump(group.jump)}. Choose another column or a wider group.`;
  } else {
    find("sentence").textContent = `${inHundred(group)} of 100 ${thirds} were good ${afterJump(group.jump)}.`;
    find("detail").textContent =
      `${percent(group.successes / group.attempts)} of ${count(group.attempts)} attempts by ${lifters()}. ` +
      `95% interval: ${percent(group.low)} to ${percent(group.high)}.`;
  }
}

function writeTable(groups) {
  find("numbers-caption").textContent =
    `Third ${LIFTS[view.lift]} after a ${view.second} second attempt: ${lifters()}.`;
  find("numbers").replaceChildren(
    ...groups.map((group) =>
      group.hidden
        ? tableRow([group.jump, `under ${data.min_group_size}`, "not shown", "not shown", "not shown"])
        : tableRow([
            group.jump,
            count(group.attempts),
            count(group.successes),
            percent(group.successes / group.attempts),
            `${percent(group.low)} to ${percent(group.high)}`,
          ]),
    ),
  );
}

function draw() {
  const groups = currentGroups();
  if (find("wall").dataset.second !== view.second) {
    buildWall();
    view.jump = null;
  }
  view.jump ??= mostCommonJump(groups);
  document.querySelector(`input[name=jump][value="${view.jump}"]`).checked = true;
  drawWall(groups);
  writeResult(groups);
  writeTable(groups);
  shown = { groups, lift: view.lift, second: view.second, lifters: lifters() };
}

// ---------- Choices

function fillWeightClasses() {
  const select = find("weight-class");
  const classes = data.weight_classes[view.sex] ?? [];
  select.replaceChildren(
    element("option", view.sex === "All" ? "pick men or women" : "all", { value: "All" }),
    ...classes.map((weight) => element("option", `${weight} kg`, { value: weight })),
  );
  select.disabled = view.sex === "All";
  view.weightClass = "All";
}

find("lifts").addEventListener("change", (event) => {
  view.lift = event.target.value;
  draw();
});

find("wall").addEventListener("change", (event) => {
  view.jump = event.target.value;
  writeResult(currentGroups());
});

find("filters").addEventListener("change", () => {
  view.second = find("second").value;
  view.equipment = find("equipment").value;
  view.weightClass = find("weight-class").value;
  if (view.sex !== find("sex").value) {
    view.sex = find("sex").value;
    fillWeightClasses();
  }
  draw();
});

// The browser may restore old choices after a reload. Start from the same view every time.
find("filters").reset();
document.querySelector("input[name=lift][value=squat]").checked = true;
find("source").textContent =
  `Release of ${day(data.release_date)}, with ${count(data.usable_attempts)} usable third attempts.`;
fillWeightClasses();
draw();
