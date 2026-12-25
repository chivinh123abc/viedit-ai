"""Data audit and exploratory summary for the 7 raw OULAD tables."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.config import (
    AT_RISK_RESULTS,
    DATA_RAW_DIR,
    EXPECTED_OULAD_FILES,
    HORIZON_WEEKS,
    REPORTS_DIR,
    TABLES_DIR,
    TEST_PRESENTATIONS,
    TRAIN_PRESENTATIONS,
    ensure_directories,
)


def load_raw_tables(raw_dir: Path = DATA_RAW_DIR) -> dict[str, pd.DataFrame]:
    """Load all 7 raw OULAD CSV tables into a dictionary.

    OULAD encodes missing values as '?' in several columns (e.g., date_unregistration,
    date_registration, imd_band, score, week_from, week_to).
    """
    tables: dict[str, pd.DataFrame] = {}
    for fname in EXPECTED_OULAD_FILES:
        path = raw_dir / fname
        if not path.is_file():
            raise FileNotFoundError(f"Missing raw OULAD table: {path}")
        tables[fname.removesuffix(".csv")] = pd.read_csv(path, na_values=["?", ""])
    return tables


def build_table_overview(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Summarize row counts, column counts, missing cells, and duplicates per table."""
    rows = []
    for name, df in tables.items():
        rows.append(
            {
                "table": name,
                "rows": int(len(df)),
                "cols": int(df.shape[1]),
                "missing_cells": int(df.isna().sum().sum()),
                "missing_pct": round(float(df.isna().mean().mean() * 100.0), 3),
                "exact_duplicates": int(df.duplicated().sum()),
            }
        )
    return pd.DataFrame(rows)


def active_enrollments(df: pd.DataFrame, cutoff: int) -> pd.Series:
    """Only enrollments confirmed at the cutoff and still open then."""
    return df["date_registration"].le(cutoff).fillna(False) & (
        df["date_unregistration"].isna() | df["date_unregistration"].gt(cutoff)
    )


def build_cohort_horizon_summary(
    student_info: pd.DataFrame, student_reg: pd.DataFrame
) -> pd.DataFrame:
    """Compute active cohort sizes and at-risk rates per horizon week and temporal split."""
    merged = student_info.merge(
        student_reg,
        on=["code_module", "code_presentation", "id_student"],
        how="left",
        validate="one_to_one",
    )
    merged["at_risk"] = merged["final_result"].isin(AT_RISK_RESULTS).astype(int)
    merged["withdrawn_only"] = (merged["final_result"] == "Withdrawn").astype(int)
    merged["split"] = merged["code_presentation"].map(
        lambda p: "train_2013"
        if p in TRAIN_PRESENTATIONS
        else ("test_2014" if p in TEST_PRESENTATIONS else "other")
    )

    records = []
    for week in HORIZON_WEEKS:
        cutoff_day = week * 7
        active_mask = active_enrollments(merged, cutoff_day)
        for split_name in ("all", "train_2013", "test_2014"):
            sub = merged if split_name == "all" else merged[merged["split"] == split_name]
            sub_active = sub[active_mask.loc[sub.index]]
            prior = sub["date_unregistration"].le(cutoff_day)
            remaining = sub.loc[~prior, "date_registration"]
            records.append(
                {
                    "horizon_week": week,
                    "cutoff_day": cutoff_day,
                    "split": split_name,
                    "total_enrolled": int(len(sub)),
                    "excluded_prior_withdrawal": int(prior.sum()),
                    "excluded_future_registration": int(remaining.gt(cutoff_day).sum()),
                    "excluded_unknown_registration": int(remaining.isna().sum()),
                    "unique_active_students": int(sub_active["id_student"].nunique()),
                    "active_students": int(len(sub_active)),
                    "at_risk_count": int(sub_active["at_risk"].sum()),
                    "at_risk_rate": round(float(sub_active["at_risk"].mean()), 4),
                    "withdrawn_after_cutoff_count": int(sub_active["withdrawn_only"].sum()),
                    "withdrawn_after_cutoff_rate": round(
                        float(sub_active["withdrawn_only"].mean()), 4
                    ),
                }
            )
    return pd.DataFrame(records)


def build_module_presentation_summary(student_info: pd.DataFrame) -> pd.DataFrame:
    """Summarize enrollment and final_result breakdown by module and presentation."""
    df = student_info.copy()
    df["at_risk"] = df["final_result"].isin(AT_RISK_RESULTS).astype(int)
    summary = (
        df.groupby(["code_module", "code_presentation"], as_index=False)
        .agg(
            n_enrollments=("id_student", "count"),
            n_unique_students=("id_student", "nunique"),
            at_risk_rate=("at_risk", "mean"),
            withdrawn_rate=("final_result", lambda s: (s == "Withdrawn").mean()),
            fail_rate=("final_result", lambda s: (s == "Fail").mean()),
            pass_rate=("final_result", lambda s: (s == "Pass").mean()),
            distinction_rate=("final_result", lambda s: (s == "Distinction").mean()),
        )
        .sort_values(["code_module", "code_presentation"])
    )
    for col in ("at_risk_rate", "withdrawn_rate", "fail_rate", "pass_rate", "distinction_rate"):
        summary[col] = summary[col].round(4)
    return summary


def run_data_audit(raw_dir: Path = DATA_RAW_DIR) -> Path:
    """Execute full OULAD data audit and save tables + markdown report."""
    ensure_directories()
    tables = load_raw_tables(raw_dir)
    overview = build_table_overview(tables)
    student_info = tables["studentInfo"]
    student_reg = tables["studentRegistration"]
    student_vle = tables["studentVle"]

    cohort_summary = build_cohort_horizon_summary(student_info, student_reg)
    mod_pres_summary = build_module_presentation_summary(student_info)

    # Check repeat students across modules/presentations & overlap between 2013 and 2014.
    train_ids = set(
        student_info.loc[
            student_info["code_presentation"].isin(TRAIN_PRESENTATIONS), "id_student"
        ]
    )
    test_ids = set(
        student_info.loc[
            student_info["code_presentation"].isin(TEST_PRESENTATIONS), "id_student"
        ]
    )
    overlap_ids = train_ids & test_ids

    # Missing value breakdown for studentInfo and studentRegistration.
    missing_info = (
        student_info.isna()
        .sum()
        .loc[lambda s: s > 0]
        .rename("missing_count")
        .to_frame()
        .assign(missing_pct=lambda d: (d["missing_count"] / len(student_info) * 100).round(3))
    )

    # Save CSV artifacts.
    overview.to_csv(TABLES_DIR / "audit_table_overview.csv", index=False)
    cohort_summary.to_csv(TABLES_DIR / "audit_horizon_cohorts.csv", index=False)
    mod_pres_summary.to_csv(TABLES_DIR / "audit_module_presentation.csv", index=False)

    # Render markdown audit report.
    report_path = REPORTS_DIR / "data_audit.md"
    final_counts = student_info["final_result"].value_counts()
    final_pct = (student_info["final_result"].value_counts(normalize=True) * 100).round(2)
    final_df = pd.DataFrame({"count": final_counts, "pct": final_pct})

    vle_min_day = int(student_vle["date"].min())
    vle_max_day = int(student_vle["date"].max())
    pre_course_pct = round(float((student_vle["date"] < 0).mean() * 100.0), 2)

    md_lines = [
        "# Báo cáo Kiểm toán Dữ liệu OULAD",
        "",
        "## 1. Tổng quan 7 bảng dữ liệu gốc",
        "",
        overview.to_markdown(index=False),
        "",
        "## 2. Phân bố nhãn kết quả học tập (`studentInfo.final_result`)",
        "",
        final_df.to_markdown(),
        "",
        "## 3. Kiểm tra trùng lặp sinh viên giữa khóa 2013 và 2014",
        "",
        f"- Tổng số lượt đăng ký (`studentInfo`): **{len(student_info):,}**",
        f"- Số sinh viên duy nhất (`id_student`): **{student_info['id_student'].nunique():,}**",
        f"- Số sinh viên duy nhất năm 2013 (`2013B`, `2013J`): **{len(train_ids):,}**",
        f"- Số sinh viên duy nhất năm 2014 (`2014B`, `2014J`): **{len(test_ids):,}**",
        f"- Số sinh viên xuất hiện ở cả 2013 và 2014: **{len(overlap_ids):,}** "
        f"({len(overlap_ids) / max(len(test_ids), 1) * 100:.2f}% tập test 2014). "
        "Cần ghi nhận rõ và kiểm tra độ nhạy khi loại hoặc giữ các sinh viên học lại/học tiếp.",
        "",
        "## 4. Phạm vi thời gian nhật ký tương tác (`studentVle`)",
        "",
        f"- Ngày tương tác nhỏ nhất / lớn nhất so với ngày khai giảng (Day 0): **{vle_min_day}** đến **{vle_max_day}**",
        f"- Tỷ lệ dòng tương tác trước khai giảng (`date < 0`): **{pre_course_pct}%**",
        "",
        "## 5. Giá trị khuyết trong `studentInfo`",
        "",
        missing_info.to_markdown() if not missing_info.empty else "Không có giá trị khuyết.",
        "",
        "## 6. Lượt đăng ký còn hiệu lực (active_students) và số người riêng biệt (unique_active_students)",
        "",
        cohort_summary.to_markdown(index=False),
        "",
        "## 7. Thống kê theo từng môn học và học kỳ",
        "",
        mod_pres_summary.to_markdown(index=False),
        "",
    ]
    report_path.write_text("\n".join(md_lines), encoding="utf-8")
    print(f"Data audit written to {report_path}")
    return report_path


if __name__ == "__main__":
    run_data_audit()
