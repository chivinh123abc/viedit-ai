"""A25 · Kiểm kê riêng nguồn và vị trí, không đọc dự đoán hoặc nhãn."""

import csv
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path


def audit(root: Path):
    data = root / "data"
    with (data / "split.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    for field in ("work_id", "family_id", "sha256"):
        if len({r[field] for r in rows}) != len(rows):
            raise ValueError(f"Trùng {field}")
    sources = {}
    for row in rows:
        file = (root / row["path"]).resolve()
        if row["allow_local"] != "true" or not file.is_relative_to((data / "originals").resolve()):
            raise PermissionError(row["work_id"])
        raw = file.read_bytes()
        if sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError("Nguồn đã thay đổi")
        sources[row["work_id"]] = row["language"], row["split"], raw.decode("utf8")
    counts, lengths, ids = Counter(), [], set()
    for line in (data / "cases.jsonl").read_text("utf8").splitlines():
        case = json.loads(line)
        cid, wid = case["case_id"], case["work_id"]
        if wid not in sources or cid in ids:
            raise ValueError(f"{cid}: mồ côi hoặc trùng")
        ids.add(cid)
        language, split, text = sources[wid]
        pos = case["position"]
        if not case["src"] or text[pos["start_char"]:pos["end_char"]] != case["src"]:
            raise ValueError(f"{cid}: lệch lát cắt")
        counts[language, split, case["task"]] += 1
        if case["task"] == "dialogue":
            lengths.append((len(case["src"]), cid))
    review = json.loads((root / "private/case_review.json").read_text("utf8"))
    if ids != {f"{wid}-{tag}" for wid in sources for tag in ("T1","D1","D2")}:
        raise ValueError("Thiếu ca")
    unusual = [cid for n, cid in lengths if n < 5 or n > 120]
    (root / "private/length_review.json").write_text(json.dumps(unusual, indent=2), "utf8")
    lines = ["# A25 · Kiểm kê trước khi dịch", "", "| Hướng | Tập | Nhan đề | Thoại |",
             "| --- | --- | ---: | ---: |"]
    for lang in ("en", "zh"):
        for split in ("train", "dev", "test"):
            lines.append(f"| {lang} → vi | {split} | {counts[lang,split,'title']} | {counts[lang,split,'dialogue']} |")
    lines += ["", f"Đã kiểm tra {len(ids)} vị trí trên {len(rows)} tệp nguồn tại máy. "
              "Không có ca mồ côi, trùng mã tác phẩm, nhóm ấn bản hoặc nội dung trùng hệt.",
              "", f"Lượt thoại dài từ {min(lengths)[0]} đến {max(lengths)[0]} ký tự. "
              f"Đánh dấu {len(unusual)} lượt dưới 5 hoặc trên 120 ký tự để đọc lại. "
              "Ngưỡng sàng lọc này không tự loại ca và có thể thiên lệch theo ngôn ngữ.",
              "", f"Còn {len(review['needs_review'])} ca cần người đọc xác nhận trước B33. "
              "Danh sách độ dài có thể giao với danh sách cần xác nhận. Không cộng gộp hai số."]
    (root / "reports/data_audit.md").write_bytes(("\n".join(lines)+"\n").encode("utf8"))


if __name__ == "__main__":
    audit(Path(__file__).resolve().parents[2])
