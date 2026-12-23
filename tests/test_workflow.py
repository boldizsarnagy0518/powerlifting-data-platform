"""Runs a shell step of the weekly workflow with a stand-in for GitHub's command line tool."""

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

WORKFLOW = Path(__file__).parents[1] / ".github" / "workflows" / "weekly.yml"
LAST_RELEASE = "2024-01-13-aaa111"

# Takes the place of gh. A download leaves one file behind, or fails when the artifact is gone.
FAKE_GH = """
gh() {
  if [ "$1 $2" = "run list" ]; then
    echo "$RUN_ID"
  elif [ -n "$ARTIFACT" ]; then
    mkdir -p data/fingerprints && touch "data/fingerprints/$ARTIFACT.parquet"
  else
    return 1
  fi
}
"""


def build_step(name: str) -> dict:
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    return next(step for step in workflow["jobs"]["build"]["steps"] if step.get("name") == name)


def find_bash() -> str | None:
    if os.name != "nt":
        return shutil.which("bash")
    # On Windows, "bash" alone may start WSL. The one that comes with Git is needed.
    git = shutil.which("git")
    folders = Path(git).resolve().parents if git else []
    return next((str(f / "bin/bash.exe") for f in folders if (f / "bin/bash.exe").exists()), None)


@pytest.mark.skipif(find_bash() is None, reason="needs bash")
@pytest.mark.parametrize(
    ("run_id", "artifact", "exit_code"),
    [
        ("123", LAST_RELEASE, 0),
        ("", "", 1),  # no earlier run
        ("123", "", 1),  # the artifact expired
        ("123", "2024-01-06-000000", 1),  # fingerprints of another release
    ],
)
def test_missing_fingerprints_stop_the_run(tmp_path, run_id, artifact, exit_code):
    (tmp_path / "release_log.csv").write_text(f"release_id,revision\n{LAST_RELEASE},aaa111\n")
    script = FAKE_GH + build_step("Get the fingerprints of the last published release")["run"]
    done = subprocess.run(
        [find_bash(), "-e", "-c", script],
        cwd=tmp_path,
        env=os.environ | {"RUN_ID": run_id, "ARTIFACT": artifact},
        capture_output=True,
        text=True,
    )
    assert done.returncode == exit_code, done.stdout + done.stderr
    assert ("::error::" in done.stdout) == (exit_code == 1)


def test_new_baseline_is_only_set_by_hand():
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    triggers = workflow[True]  # YAML 1.1 reads the key "on" as true
    # A scheduled run has no inputs, so new_baseline is empty there.
    assert sorted(triggers) == ["schedule", "workflow_dispatch"]
    assert triggers["workflow_dispatch"]["inputs"]["new_baseline"]["default"] is False
    # Nothing in the repository starts this workflow or sets the variable to a fixed value.
    for file in WORKFLOW.parent.glob("*.yml"):
        text = file.read_text(encoding="utf-8")
        assert "gh workflow run" not in text
        values = re.findall(r"NEW_BASELINE: *(.*)", text)
        assert set(values) <= {"${{ inputs.new_baseline }}"}


def test_new_baseline_skips_all_comparisons():
    step = build_step("Get the fingerprints of the last published release")
    assert step["if"] == "${{ !inputs.new_baseline }}"
    for name in ("Download and validate", "Write the data for the page"):
        assert build_step(name)["env"]["NEW_BASELINE"] == "${{ inputs.new_baseline }}"


def test_old_fingerprints_do_not_fill_the_free_storage():
    # GitHub Free has 500 MB. A weekly artifact holds two releases of about 65 MB each.
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    uploads = [step["with"] for step in workflow["jobs"]["build"]["steps"] if "with" in step]
    days = next(w["retention-days"] for w in uploads if w.get("name") == "fingerprints")
    assert days > 14  # one missed week must not lose them
    assert -(-days // 7) * 2 * 65 < 500
    message = build_step("Get the fingerprints of the last published release")["run"]
    assert f"kept for {days} days" in message
