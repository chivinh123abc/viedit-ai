"""A24 · Ghép phiếu chọn trước khi dịch. Chạy python -m src.datasets.build_cases."""

import csv
import json
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

from jsonschema import Draft202012Validator

from src.contracts import EditCase


def _rows(path: Path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _location(row, start, end):
    return dict(segment_id=row["segment_id"], chapter=row["chapter"], page=None,
                paragraph=row["paragraph"], start_char=start, end_char=end)


def assemble(work, segments, picks, text, validator):
    """Không suy đoán người nói. Định vị từng lượt, kể cả khi cùng đoạn."""
    wid = work["work_id"]
    cases, review = [], []
    previous_end = 0
    for tag, pick in zip(("T1", "D1", "D2"), sorted(picks, key=lambda p: int(p["start_char"])), strict=True):
        task = "title" if tag == "T1" else "dialogue"
        sid = pick["segment_id"]
        row = segments[sid]
        evidence = segments[pick["evidence_segment_id"]]
        start, end = int(pick["start_char"]), int(pick["end_char"])
        if (pick["work_id"] != wid or pick["task"] != task
                or pick["needs_review"] not in ("true", "false")):
            raise ValueError("Sai tác phẩm, loại ca hoặc cờ rà soát")
        for item in (row, evidence):
            a, b = item["start_char"], item["end_char"]
            if (item["work_id"] != wid or item["split"] != work["split"]
                    or not 0 <= a < b <= len(text) or text[a:b] != item["text"]):
                raise ValueError("Đoạn không khớp nguồn đã khóa")
        if not row["start_char"] <= start < end <= row["end_char"] or start < previous_end:
            raise ValueError("Vị trí trùng hoặc vượt đoạn")
        previous_end = end
        if task == "title" and (row["paragraph"] != 1 or text[start:end] != work["title_src"]):
            raise ValueError("Sai nhan đề nguồn")
        if task == "dialogue" and row["paragraph"] == 1:
            raise ValueError("Không chọn thoại trong nhan đề")
        message = EditCase(schema_version="1.0", work_id=wid, case_id=f"{wid}-{tag}",
                           task=task, segment_id=sid, src=text[start:end],
                           speaker=pick["speaker"] or None, listener=pick["listener"] or None,
                           cue=pick["cue"])
        case = dict(message.model_dump(), position=_location(row, start, end),
                    evidence=[_location(evidence, evidence["start_char"], evidence["end_char"])])
        validator.validate(case)
        cases.append(case)
        if pick["needs_review"] == "true" or (task == "dialogue" and not (message.speaker and message.listener)):
            review.append(message.case_id)
    return cases, review


def build(root: Path):
    data, private = root / "data", root / "private"
    validator = Draft202012Validator(json.loads((root / "schemas/case.json").read_text("utf-8")))
    catalog = _rows(data / "split.csv")
    works = {w["work_id"]: w for w in catalog}
    if not works or len(works) != len(catalog):
        raise ValueError("Danh mục rỗng hoặc trùng mã tác phẩm")
    segments, picks = defaultdict(dict), defaultdict(list)
    for line in (data / "segments.jsonl").read_text("utf-8").splitlines():
        row = json.loads(line)
        wid, sid = row["work_id"], row["segment_id"]
        if wid not in works or sid in segments[wid]:
            raise ValueError("Đoạn trùng hoặc ngoài bản chia")
        segments[wid][sid] = row
    for owner in "ABCD":
        for pick in _rows(private / f"picks_{owner}.csv"):
            if pick["work_id"] not in works:
                raise ValueError("Phiếu ngoài bản chia")
            picks[pick["work_id"]].append(pick)

    cases, review, excluded = [], [], {}
    for wid, work in sorted(works.items()):
        if len(picks[wid]) != 3:
            excluded[wid] = f"Cần 3 vị trí, nhận {len(picks[wid])}"
            continue
        if work["allow_local"] != "true":
            raise PermissionError(wid)
        path = (root / work["path"]).resolve()
        if not path.is_relative_to((data / "originals").resolve()):
            raise ValueError("Đường dẫn ngoài kho nguyên tác")
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != work["sha256"]:
            raise ValueError(f"{wid}: tệp nguồn thay đổi")
        try:
            group, flagged = assemble(work, segments[wid], picks[wid], raw.decode("utf-8"), validator)
        except (KeyError, ValueError) as exc:
            raise ValueError(f"{wid}: phiếu sai, dừng trước khi xuất") from exc
        cases.extend(group)
        review.extend(flagged)

    result = {"cases": len(cases), "excluded": excluded, "needs_review": review}
    output = data / "cases.jsonl"
    content = "".join(json.dumps(c, ensure_ascii=False) + "\n" for c in cases).encode("utf-8")
    if output.exists() and output.read_bytes() != content:
        raise ValueError("Danh sách ca đã tồn tại và khác lần chạy này. Kiểm tra trước khi thay.")
    if not output.exists():
        output.write_bytes(content)
    (private / "case_review.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), "utf-8")
    return result


if __name__ == "__main__":
    result = build(Path(__file__).resolve().parents[2])
    print(result["cases"], "ca,", len(result["excluded"]), "truyện thiếu,", len(result["needs_review"]), "cần rà")
