"""Checks the fixed texts of the page. Its numbers are compared in checks/page_check.py."""

import re
from pathlib import Path

ROOT = Path(__file__).parents[1]
TITLE = "Third Attempts: success rate by jump size"


def read(path: str) -> str:
    return re.sub(r"\s+", " ", (ROOT / path).read_text(encoding="utf-8"))


def test_the_title_gives_no_advice():
    main_page = read("site/index.html")
    assert f"<title>{TITLE}</title>" in main_page
    assert f"<h1>{TITLE}</h1>" in main_page
    for page in ("site/data-quality/index.html", "site/releases/index.html"):
        assert f'<a href="../">{TITLE}</a>' in read(page)
    assert read("README.md").startswith(f"# {TITLE} ")


def test_the_release_changes_are_called_estimates():
    page = read("site/data-quality/index.html")
    parts = "name, date, meet, event, equipment or division"
    assert f"a corrected {parts} appears as one removed and one added result" in page
    assert "the counts are estimates" in page


def test_the_duplicate_rule_is_called_our_own_assumption():
    # OpenPowerlifting has no such rule, so nobody may read it as theirs.
    page = read("site/data-quality/index.html")
    assert "we count the least supportive one. That is our own assumption" in page
    assert "not a rule of OpenPowerlifting" in page
    assert "**This is our own assumption, not a rule of OpenPowerlifting" in read(
        "docs/DOMAIN_RULES.md"
    )


def test_the_old_address_of_the_release_changes_still_works():
    page = read("site/releases/index.html")
    assert '<meta http-equiv="refresh" content="0; url=../data-quality/#releases">' in page
    assert '<a href="../data-quality/#releases">' in page
    assert 'id="releases"' in read("site/data-quality/index.html")


def test_the_limits_are_on_the_main_page():
    page = read("site/index.html")
    # Always visible on the first screen.
    first_screen = page.split('class="legend"')[0]
    assert "this shows what happened, not what a jump does to your chances" in first_screen
    # Below it, the limits stand in the open and not in a part that has to be unfolded.
    limits = page.split("What the lights cannot say")[1].split("<details")[0]
    for text in (
        "These are past attempts, each with the jump that the lifter chose.",
        "The data has no record of how hard the second was.",
        "Many federations publish only the best lift, so their attempts are missing.",
        "Lifters who skipped the third attempt are not counted.",
    ):
        assert text in limits


def test_the_page_says_that_a_label_is_the_usual_jump():
    note = (
        "Most jumps are exactly these sizes. The few in between, for example from pound meets or "
        "record attempts, count in the next larger"
    )
    assert f"{note} column." in read("site/index.html")
    assert f"{note} row." in read("README.md")


def test_the_story_never_reads_as_advice():
    # The comparison after a miss looks like a tip to add weight, so these words belong to it.
    story = read("site/story.js")
    for text in (
        "The file does not say why.",
        "So these groups may have been different before the third.",
        "This is what happened, and not a reason to add weight.",
        "This compares two groups of lifts. It does not say that the miss made the difference.",
    ):
        assert text in story
