from pathlib import Path

from code_review_agent.diff import parse_diff, valid_lines_map

FIXTURE = Path(__file__).parent / "fixtures" / "sample.diff"


def test_parse_diff_added_lines():
    text = FIXTURE.read_text()
    changes = parse_diff(text)
    assert {c.file for c in changes} == {"app.py"}
    assert len(changes) == 6
    assert changes[1].new_line == 2
    assert "API_KEY" in changes[1].content


def test_valid_lines_map():
    m = valid_lines_map(FIXTURE.read_text())
    assert m["app.py"] == {1, 2, 3, 4, 5, 6}
