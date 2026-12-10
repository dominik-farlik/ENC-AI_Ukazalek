import json

import pytest

from app.tutorial import parse_tutorial, tutorial_to_markdown

Q = {"question": "Q?", "options": ["a", "b", "c"], "correct": 1, "explanation": "E"}
BASE = {
    "title": "Pravěk",
    "lessons": [{"title": "Mise", "intro": "Úvod", "question": Q,
                 "demo": {"title": "D", "categories": ["A", "B"], "cases": [{"text": "x", "answer": 7}]}}],
    "test": [Q, {**Q, "correct": 9}, {"question": "bez možností"}],
    "summary": ["S"],
}


def test_parse_fenced_and_lenient():
    t = parse_tutorial("Tady je:\n```json\n" + json.dumps(BASE, ensure_ascii=False) + "\n```")
    assert t.lessons[0].demo is None  # rozbitá ukázka se zahodí, tutoriál zůstane
    assert len(t.test) == 1  # neplatné otázky písemky se zahodí
    md = tutorial_to_markdown(t)
    assert "Mise 1 z 1" in md and "správně b" in md and "Co si musím zapamatovat" in md


@pytest.mark.parametrize("bad", ["žádný json", "{nevalidní", json.dumps({"title": "bez misí", "lessons": []}),
                                 json.dumps({**BASE, "lessons": [{"title": "x", "intro": "y", "question": {**Q, "correct": 5}}]})])
def test_parse_errors(bad):
    with pytest.raises(ValueError):
        parse_tutorial(bad)
