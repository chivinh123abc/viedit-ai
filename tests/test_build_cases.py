import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from src.datasets.build_cases import assemble


def sample():
    text = "雨\n\n「去。」「回！」"
    work = dict(work_id="w", split="train", title_src="雨")
    segments = {}
    picks = []
    for n, (start, end) in enumerate(((0, 1), (4, 6), (8, 10))):
        sid = "s002" if n else "s001"
        a, b = (3, len(text)) if n else (0, 1)
        segments[sid] = dict(work_id="w", split="train", segment_id=sid, chapter=1,
                             paragraph=2 if n else 1, start_char=a, end_char=b, text=text[a:b])
        picks.append(dict(work_id="w", segment_id=sid, evidence_segment_id=sid, speaker="",
                          listener="", cue="Xem lại", needs_review="false",
                          task="dialogue" if n else "title", start_char=start, end_char=end))
    schema = Path(__file__).resolve().parents[1] / "schemas/case.json"
    return work, segments, picks, text, Draft202012Validator(json.loads(schema.read_text("utf8")))


def test_two_lines_in_one_paragraph():
    args = sample()
    args[2].reverse()
    cases, review = assemble(*args)
    assert [c["src"] for c in cases] == ["雨", "去。", "回！"]
    assert review == ["w-D1", "w-D2"]


def test_rejects_overlap_and_wrong_work():
    args = sample()
    args[2][2]["start_char"] = 5
    with pytest.raises(ValueError):
        assemble(*args)
    args = sample()
    args[1]["s002"]["work_id"] = "other"
    with pytest.raises(ValueError):
        assemble(*args)
