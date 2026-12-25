// The story below the first screen. The same 100 lights go from the second attempt to the third.
// It always shows everybody, so it follows the lift of the first screen but not the filters.

import { count, svgElement } from "./format.js";
import { JUMPS } from "./jumps.js";

const LIGHTS = 100;
const LIFTS = {
  squat: ["squat", "squats"],
  bench: ["bench press", "bench presses"],
  deadlift: ["deadlift", "deadlifts"],
};

// The field is 100 wide. The lights stand on the line at 97, and the captions are below it.
const FLOOR = 97;
const CAPTION = 104.5;

const find = (id) => document.getElementById(id);
const inHundred = (part, whole) => Math.round((part / whole) * LIGHTS);
const add = (groups) =>
  groups.reduce((sum, [attempts, successes]) => [sum[0] + attempts, sum[1] + successes], [0, 0]);
const lights = (kind, n) => Array(n).fill(kind);

// One pile of lights, filled from the bottom, row by row.
function pile(kinds, middle, perRow, cell) {
  const left = middle - (perRow * cell) / 2;
  return kinds.map((kind, i) => ({
    kind,
    cx: left + ((i % perRow) + 0.5) * cell,
    cy: FLOOR - (Math.floor(i / perRow) + 0.5) * cell,
    r: cell * 0.43,
  }));
}

// Several piles with lights of the same size. They get smaller when a pile would not fit.
function piles(all, largestCell) {
  const rows = Math.max(...all.map(({ kinds, perRow }) => Math.ceil(kinds.length / perRow)));
  const cell = Math.min(largestCell, FLOOR / rows);
  return all.flatMap(({ kinds, middle, perRow }) => pile(kinds, middle, perRow, cell));
}

// ---------- Numbers

function numbers(data, lift) {
  const groups = (second) => data.groups[[lift, "All", "All", "All", second].join("|")] ?? {};
  // Without every jump size this would not be everybody.
  if (["made", "missed"].some((second) => data.jumps[second].some((jump) => !groups(second)[jump]))) return null;

  const made = add(Object.values(groups("made")));
  const missed = add(Object.values(groups("missed")));
  const madeLights = inHundred(made[0], made[0] + missed[0]);
  const choices = data.jumps.missed.map((jump) => {
    const [attempts, successes] = groups("missed")[jump];
    return { jump, attempts, rate: successes / attempts, lights: inHundred(attempts, missed[0]) };
  });
  // The three piles have to be 100 lights together, so the largest one takes the rounding.
  const largest = choices.reduce((a, b) => (b.attempts > a.attempts ? b : a));
  largest.lights += LIGHTS - choices.reduce((sum, choice) => sum + choice.lights, 0);
  return {
    all: made[0] + missed[0],
    made: { lights: madeLights, rate: made[1] / made[0] },
    missed: { lights: LIGHTS - madeLights, rate: missed[1] / missed[0] },
    choices,
    largest,
  };
}

function wholeFile(data) {
  const all = Object.values(data.lifts_in_file).reduce((a, b) => a + b, 0);
  const used = inHundred(data.lifts_in_file.usable ?? 0, all);
  const unknown = inHundred(data.lifts_in_file["attempts not reported"] ?? 0, all);
  return { used, unknown, ruledOut: LIGHTS - used - unknown };
}

// ---------- Steps: where the lights stand, and the words next to them

const good = (group) => Math.round(group.lights * group.rate);
const results = (group) => [...lights("white", good(group)), ...lights("red", group.lights - good(group))];
const rate = (group) => Math.round(group.rate * 100);

const CHOICE_PLACES = [{ middle: 21, perRow: 6 }, { middle: 66, perRow: 3 }, { middle: 91, perRow: 2 }];
const CHOICE_NAMES = { "same weight": "same again", "up to 5 kg more": "+2.5 or 5 kg", "over 5 kg more": "over +5 kg" };

function choicePiles(choices, kindsOf, numberOf) {
  return {
    places: piles(choices.map((choice, i) => ({ kinds: kindsOf(choice), ...CHOICE_PLACES[i] })), 7),
    captions: choices.map((choice, i) => [CHOICE_PLACES[i].middle, numberOf(choice), CHOICE_NAMES[choice.jump]]),
  };
}

function tell(data, lift) {
  const n = numbers(data, lift);
  if (!n) return null;
  const [one, many] = LIFTS[lift];
  const [same, little, more] = n.choices;
  const file = wholeFile(data);
  const everybody = ["made", "missed"].flatMap((second) =>
    Object.keys(LIFTS).flatMap((l) => Object.values(data.groups[[l, "All", "All", "All", second].join("|")] ?? {})));
  const [attempts, successes] = add(everybody);
  const used = { lights: file.used, rate: successes / attempts };
  const afterMiss = choicePiles(n.choices, results, (choice) => `${rate(choice)}%`);

  return {
    seconds: {
      places: pile([...lights("white", n.made.lights), ...lights("red", n.missed.lights)], 50, 10, 9.7),
      captions: [[50, "", "100 second attempts"]],
      heading: `Take 100 ${many} on the second attempt. ${n.made.lights} are good, ${n.missed.lights} are missed.`,
      text: `Every light is one lift with a known second and third attempt. All ${count(n.all)} such ${many} in the file are scaled down to 100.`,
    },
    thirds: {
      places: piles([
        { kinds: results(n.made), middle: 32, perRow: 8 },
        { kinds: results(n.missed), middle: 87, perRow: 3 },
      ], 8),
      captions: [[32, `${rate(n.made)}%`, "after a made second"], [87, `${rate(n.missed)}%`, "after a miss"]],
      heading: `Then the third: ${rate(n.made)} of 100 are good after a made second, ${rate(n.missed)} after a miss.`,
      text: `Of the ${n.made.lights} good seconds, ${good(n.made)} were followed by a good third. Of the ${n.missed.lights} misses, ${good(n.missed)} were. This compares two groups of lifts. It does not say that the miss made the difference.`,
    },
    choice: {
      ...choicePiles(n.choices, (choice) => lights("off", choice.lights), (choice) => choice.lights),
      heading: `Now 100 missed seconds. ${n.largest.lights} times the lifter ${n.largest === same ? "takes the same weight again" : `chooses ${JUMPS[n.largest.jump].label}`}.`,
      text: `${same.lights} times it is the same weight, ${little.lights} times about 2.5 or 5 kg more, and ${more.lights} times more than that. The rules do not allow less weight.`,
    },
    results: {
      ...afterMiss,
      heading: `With the same weight, ${rate(same)} of 100 were good. With about 2.5 or 5\u00a0kg more, ${rate(little)}.`,
      text: `That is ${count(same.attempts)} third ${many} with the missed weight again, and ${count(little.attempts)} with about 2.5 or 5 kg more. With over 5 kg more it was ${rate(more)} of 100, from ${count(more.attempts)}.`,
    },
    why: {
      ...afterMiss,
      heading: "The file does not say why.",
      text: `A second ${one} can be too heavy. It can also be strong and still get red lights, ${lift === "squat" ? "for depth or " : ""}for moving before a command. So these groups may have been different before the third. This is what happened, and not a reason to add weight.`,
    },
    file: {
      places: pile([...results(used), ...lights("rule", file.ruledOut), ...lights("off", file.unknown)], 50, 10, 9.7),
      captions: [[50, "", "100 lifts of all kinds from the file"]],
      heading: `And ${file.unknown} of 100 lifts have no attempts on record.`,
      text: `Only ${file.used} of 100 lifts in the file can be used on this page. ${file.ruledOut} more were left out by a rule. They are grey here.`,
    },
  };
}

// ---------- Drawing

export function startStory(data) {
  const section = find("story");
  const field = find("field");
  const articles = [...section.querySelectorAll("article")];
  const circles = Array.from({ length: LIGHTS }, () => svgElement("circle", {}));
  const captions = svgElement("g", {});
  field.append(...circles, captions);
  let steps = null;

  function draw(name) {
    field.dataset.step = name;
    const { places, captions: words } = steps[name];
    circles.forEach((circle, i) => {
      const { kind, cx, cy, r } = places[i];
      circle.setAttribute("class", kind);
      circle.setAttribute("cx", cx);
      circle.setAttribute("cy", cy);
      circle.setAttribute("r", r);
    });
    captions.replaceChildren(...words.flatMap(([x, number, label]) => {
      const big = svgElement("text", { class: "big", x, y: CAPTION });
      const small = svgElement("text", { x, y: CAPTION + 5.5 });
      big.textContent = number;
      small.textContent = label;
      return number === "" ? [small] : [big, small];
    }));
  }

  // The step at one line of the screen decides what the lights show. Phones have the lights on
  // top, so their line is lower. The page scrolls as usual.
  const wide = matchMedia("(min-width: 62rem)");
  let watcher = null;
  function watch() {
    watcher?.disconnect();
    watcher = new IntersectionObserver((entries) => {
      const entered = entries.find(({ isIntersecting }) => isIntersecting);
      if (entered && steps) draw(entered.target.dataset.step);
    }, { rootMargin: wide.matches ? "-50% 0px -49% 0px" : "-72% 0px -27% 0px" });
    articles.forEach((article) => watcher.observe(article));
  }

  function setLift(lift) {
    steps = tell(data, lift);
    section.querySelector(`input[value=${lift}]`).checked = true;
    field.closest(".field").hidden = !steps;
    for (const article of articles) {
      article.hidden = !steps && article !== articles[0];
      const { heading, text } = steps?.[article.dataset.step] ?? {
        heading: "Too few attempts to show.", text: `Some jumps have fewer than ${data.min_group_size} attempts.`,
      };
      article.querySelector("h2").textContent = heading;
      article.querySelector("p").textContent = text;
    }
    if (steps) draw(field.dataset.step ?? articles[0].dataset.step);
  }

  find("story-lifts").addEventListener("change", (event) => setLift(event.target.value));
  wide.addEventListener("change", watch);
  setLift("squat");
  watch();
  return { setLift };
}
