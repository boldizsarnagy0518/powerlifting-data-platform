// Runs before the first paint, so a saved light theme does not flash dark.
const root = document.documentElement;

function readTheme() {
  try {
    return localStorage.getItem("theme") === "light" ? "light" : "dark";
  } catch {
    return "dark"; // Storage can be blocked. The page still works.
  }
}

root.dataset.theme = readTheme();

document.addEventListener("DOMContentLoaded", () => {
  const button = document.getElementById("theme");
  const showLabel = () => {
    button.textContent = root.dataset.theme === "dark" ? "Light theme" : "Dark theme";
  };
  showLabel();
  button.addEventListener("click", () => {
    root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
    showLabel();
    try {
      localStorage.setItem("theme", root.dataset.theme);
    } catch {
      // The switch works for this visit only.
    }
  });
});
