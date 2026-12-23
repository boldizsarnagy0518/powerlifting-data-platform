import { count, day, load, tableRow } from "../format.js";

const find = (id) => document.getElementById(id);
const release = await load("../data/releases.json");

find("release").textContent =
  "OpenPowerlifting publishes a new file every week. This site uses the release of " +
  `${day(release.release_date)}. It has revision ${release.revision} and ${count(release.row_count)} results.`;

if (release.previous_release_id) {
  find("comparison").textContent = `Compared with release ${release.previous_release_id}:`;
  find("change-rows").replaceChildren(
    ...["added", "changed", "removed", "unchanged"].map((change) => tableRow([change, count(release[change])])),
  );
  find("changes").hidden = false;
} else {
  find("comparison").textContent =
    "This is the first release tracked here, so there is nothing to compare it with yet. " +
    "The counts of added, changed and removed results will appear after the next release.";
}

find("shared-keys").textContent =
  `Some results share their key with another result: ${count(release.results_sharing_a_key)} in this release. ` +
  "Their totals are right, but a change may be paired with the wrong one of them.";
