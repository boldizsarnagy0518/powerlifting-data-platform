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
