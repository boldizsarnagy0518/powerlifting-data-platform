from pipeline.release_log import FIELDS, append_release, previous_release_id, read_log


def release(release_id: str, rules: str) -> dict:
    return dict.fromkeys(FIELDS, "0") | {"release_id": release_id, "rules": rules}


def test_a_rule_change_gets_its_own_line(tmp_path):
    log = tmp_path / "release_log.csv"
    assert append_release(log, release("2024-01-13-aaa111", "1 (old)"))
    # The same file counted again. Only new rules make a new line.
    assert not append_release(log, release("2024-01-13-aaa111", "1 (old)"))
    assert append_release(log, release("2024-01-13-aaa111", "2 (new, with a comma)"))
    assert append_release(log, release("2024-01-20-bbb222", "2 (new, with a comma)"))
    assert [(line["release_id"], line["rules"]) for line in read_log(log)] == [
        ("2024-01-13-aaa111", "1 (old)"),
        ("2024-01-13-aaa111", "2 (new, with a comma)"),
        ("2024-01-20-bbb222", "2 (new, with a comma)"),
    ]
    # A release is never its own previous release.
    assert previous_release_id(log, "2024-01-13-aaa111") is None
    assert previous_release_id(log, "2024-01-20-bbb222") == "2024-01-13-aaa111"
