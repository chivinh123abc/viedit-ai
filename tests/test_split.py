import json

import unittest
try:
    import pandas as pd
except ImportError:
    raise unittest.SkipTest("Cần cài phụ thuộc ML")
from src.datasets.split import build_split, lock_split


def test_locked_split_is_stable_and_excludes_calibration(tmp_path):
    (tmp_path / "calibration").mkdir()
    (tmp_path / "calibration/manifest.json").write_text(json.dumps({
        "excluded_family_ids": ["pilot"], "sources": [{"work_id": "held"}],
    }))
    for lang in ("en", "zh"):
        rows = [dict(language=lang, work_id=f"{lang}{i}", family_id=f"{lang}{i}",
                     sha256=f"{lang}{i}", allow_local="true", pool="main") for i in range(20)]
        rows += [dict(rows[0], work_id="held", family_id="pilot"),
                 dict(rows[0], work_id=f"{lang}copy"), dict(rows[1], pool="reserve")]
        pd.DataFrame(rows).to_csv(tmp_path / f"sources_{lang}.csv", index=False)
    selected = build_split(tmp_path)
    for _, group in selected.groupby("language"):
        assert group.split.value_counts().to_dict() == {"train": 12, "dev": 4, "test": 4}
    assert selected.family_id.nunique() == selected.work_id.nunique() == 40
    assert "held" not in selected.work_id.values
    path = lock_split(tmp_path)
    assert lock_split(tmp_path) == path
    path.write_text("keep")
    with unittest.TestCase().assertRaisesRegex(ValueError, "đã khóa"):
        lock_split(tmp_path)
    assert path.read_text() == "keep"
