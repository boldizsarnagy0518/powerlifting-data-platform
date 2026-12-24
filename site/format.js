// Small helpers shared by the pages.

export const count = (value) => value.toLocaleString("en-US");
export const percent = (share, digits = 1) => `${(share * 100).toFixed(digits)}%`;
export const day = (iso) =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-GB", {
    day: "numeric", month: "long", year: "numeric", timeZone: "UTC",
  });

export function element(tag, text = "", attributes = {}) {
  const node = document.createElement(tag);
  node.textContent = text;
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  return node;
}

export function svgElement(tag, attributes) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  return node;
}

// One table row. The first cell is the row header.
export function tableRow(cells) {
  const row = document.createElement("tr");
  row.append(...cells.map((cell, i) => (i ? element("td", cell) : element("th", cell, { scope: "row" }))));
  return row;
}

export async function load(url) {
  try {
    const response = await fetch(url);
    if (!response.ok) throw new Error(`${url}: ${response.status}`);
    return await response.json();
  } catch (error) {
    document.querySelector("main").append(
      element("p", "The numbers could not be loaded. Please reload the page.", { class: "message", role: "alert" }),
    );
    throw error;
  }
}
