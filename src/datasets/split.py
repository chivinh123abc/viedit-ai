"""A23 · Chia theo truyện, loại bộ hiệu chỉnh và bản trùng trước khi lấy mẫu."""

import json
from pathlib import Path

import pandas as pd


def build_split(data: Path, seed: int = 42) -> pd.DataFrame:
    manifest = json.loads((data / "calibration/manifest.json").read_text(encoding="utf-8"))
    excluded = set(manifest["excluded_family_ids"])
    blocked = {source["work_id"] for source in manifest["sources"]}
    rows = []
    for lang in ("en", "zh"):
        frame = pd.read_csv(data / f"sources_{lang}.csv", dtype=str, keep_default_na=False)
        if not frame.language.eq(lang).all():
            raise ValueError(f"Sai ngôn ngữ trong danh mục {lang}")
        eligible = frame.loc[
            frame.pool.eq("main") & frame.allow_local.eq("true")
            & ~frame.work_id.isin(blocked) & ~frame.family_id.isin(excluded)
        ].copy()
        for key in ("work_id", "family_id", "sha256"):
            if eligible[key].str.strip().eq("").any():
                raise ValueError(f"Thiếu {key}")
        rows.append(eligible)
    selected = pd.concat(rows, ignore_index=True).sort_values("work_id")
    # Không tự chọn giữa các hồ sơ mâu thuẫn về quyền hoặc nguồn gốc.
    if selected.drop_duplicates().work_id.duplicated().any():
        raise ValueError("Mã tác phẩm có hồ sơ mâu thuẫn")
    selected = selected.drop_duplicates("family_id").drop_duplicates("sha256")
    parts = []
    for lang in ("en", "zh"):
        group = selected.loc[selected.language.eq(lang)]
        if len(group) != 20:
            raise ValueError(f"{lang} có {len(group)} truyện hợp lệ, cần 20 để khóa 12/4/4")
        group = group.sample(frac=1, random_state=seed).copy()
        group["split"] = ["train"] * 12 + ["dev"] * 4 + ["test"] * 4
        group["seed"] = seed
        parts.append(group)
    result = pd.concat(parts, ignore_index=True)
    for key in ("work_id", "family_id", "sha256"):
        if result.groupby(key)["split"].nunique().gt(1).any():
            raise ValueError(f"Giao tập tại {key}")
    return result


def lock_split(data: Path) -> Path:
    target = data / "split.csv"
    payload = build_split(data).to_csv(index=False, lineterminator="\n").encode("utf-8-sig")
    if target.exists():
        if target.read_bytes() != payload:
            raise ValueError("Dữ liệu thay đổi. Giữ nguyên bản chia đã khóa để đối chiếu.")
    else:
        with target.open("xb") as out:
            out.write(payload)
    return target
