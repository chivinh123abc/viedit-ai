"""Leakage-free weekly feature engineering for OULAD early warning."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from src.config import (
    AT_RISK_RESULTS,
    DATA_PROCESSED_DIR,
    DATA_RAW_DIR,
    HORIZON_WEEKS,
    KEY_COLS,
    TEST_PRESENTATIONS,
    TRAIN_PRESENTATIONS,
    ensure_directories,
)
from src.data_audit import active_enrollments, load_raw_tables

TOP_ACTIVITY_TYPES = (
    "oucontent",
    "forumng",
    "quiz",
    "subpage",
    "resource",
    "homepage",
    "url",
    "ouwiki",
)

DEMO_REG_CATEGORICALS = (
    "gender",
    "region",
    "highest_education",
    "imd_band",
    "age_band",
    "disability",
    "presentation_term",
)

DEMO_REG_NUMERICS = (
    "num_of_prev_attempts",
    "studied_credits",
    "date_registration",
    "is_late_registration",
    "module_presentation_length",
)


def get_feature_groups(df: pd.DataFrame) -> dict[str, list[str]]:
    """Return column lists grouped by feature modality for ablation studies."""
    demo_cols = [c for c in (*DEMO_REG_CATEGORICALS, *DEMO_REG_NUMERICS) if c in df.columns]
    assess_cols = [c for c in df.columns if c.startswith("assess_")]
    vle_cols = [c for c in df.columns if c.startswith("vle_")]
    rel_cols = [c for c in df.columns if c.startswith("rel_")]
    return {
        "demo_reg": demo_cols,
        "assessments": assess_cols,
        "vle": vle_cols,
        "peer_relative": rel_cols,
        "module_id": ["code_module"] if "code_module" in df.columns else [],
    }


def _build_base_cohort(
    student_info: pd.DataFrame,
    student_reg: pd.DataFrame,
    courses: pd.DataFrame,
    cutoff_day: int,
) -> pd.DataFrame:
    """Build active student cohort at cutoff_day, excluding prior withdrawals."""
    base = student_info.merge(
        student_reg,
        on=list(KEY_COLS),
        how="left",
        validate="one_to_one",
    ).merge(
        courses,
        on=["code_module", "code_presentation"],
        how="left",
        validate="many_to_one",
    )

    base = base.loc[active_enrollments(base, cutoff_day)].copy()

    base["at_risk"] = base["final_result"].isin(AT_RISK_RESULTS).astype(int)
    base["withdrawn_only"] = (base["final_result"] == "Withdrawn").astype(int)
    base["presentation_term"] = base["code_presentation"].str[-1]
    base["split"] = base["code_presentation"].map(
        lambda p: "train_2013"
        if p in TRAIN_PRESENTATIONS
        else ("test_2014" if p in TEST_PRESENTATIONS else "other")
    )

    for col in ("gender", "region", "highest_education", "imd_band", "age_band", "disability"):
        base[col] = base[col].fillna("Missing").astype(str)

    base["is_late_registration"] = (base["date_registration"].fillna(0) > 0).astype(int)
    base["date_registration"] = base["date_registration"].fillna(0.0)
    return base


def _build_assessment_features(
    base_keys: pd.DataFrame,
    assessments: pd.DataFrame,
    student_assessment: pd.DataFrame,
    cutoff_day: int,
) -> pd.DataFrame:
    """Aggregate assessment behavior strictly up to cutoff_day (no future leakage)."""
    # Only non-exam assessments with known due date <= cutoff_day count as 'due'.
    due_assess = assessments[
        (assessments["assessment_type"] != "Exam")
        & assessments["date"].notna()
        & (assessments["date"] <= cutoff_day)
    ].copy()

    due_counts = (
        due_assess.groupby(["code_module", "code_presentation"], as_index=False)
        .agg(
            assess_n_due=("id_assessment", "count"),
            assess_due_weight_sum=("weight", "sum"),
        )
    )

    # Join submissions with assessment metadata, strictly filtering date_submitted <= cutoff_day
    # and excluding final exams or assessments scheduled after cutoff_day.
    subs = student_assessment.merge(
        assessments[
            ["id_assessment", "code_module", "code_presentation", "assessment_type", "date", "weight"]
        ],
        on="id_assessment",
        how="inner",
    )
    subs = subs[
        (subs["date_submitted"] <= cutoff_day)
        & (subs["assessment_type"] != "Exam")
        & (subs["date"] <= cutoff_day)
    ].copy()

    subs["days_before_due"] = subs["date"] - subs["date_submitted"]
    subs["is_late"] = (subs["date_submitted"] > subs["date"]).fillna(False).astype(int)
    subs["is_fail_score"] = (subs["score"] < 40.0).fillna(False).astype(int)
    subs["weighted_num"] = subs["score"].fillna(0.0) * subs["weight"].fillna(0.0)
    subs["valid_weight"] = np.where(subs["score"].notna(), subs["weight"].fillna(0.0), 0.0)

    subs_sorted = subs.sort_values(["code_module", "code_presentation", "id_student", "date_submitted"])

    agg = (
        subs_sorted.groupby(list(KEY_COLS), as_index=False)
        .agg(
            assess_n_submitted=("id_assessment", "count"),
            assess_mean_score=("score", "mean"),
            assess_min_score=("score", "min"),
            assess_max_score=("score", "max"),
            assess_std_score=("score", "std"),
            assess_first_score=("score", "first"),
            assess_last_score=("score", "last"),
            assess_weighted_num=("weighted_num", "sum"),
            assess_valid_weight=("valid_weight", "sum"),
            assess_n_failed=("is_fail_score", "sum"),
            assess_n_late=("is_late", "sum"),
            assess_mean_days_before_due=("days_before_due", "mean"),
            assess_min_days_before_due=("days_before_due", "min"),
        )
    )

    agg["assess_weighted_score"] = np.where(
        agg["assess_valid_weight"] > 0,
        agg["assess_weighted_num"] / agg["assess_valid_weight"],
        agg["assess_mean_score"],
    )
    agg["assess_score_trend"] = np.where(
        agg["assess_n_submitted"] >= 2,
        agg["assess_last_score"] - agg["assess_first_score"],
        0.0,
    )
    agg = agg.drop(columns=["assess_weighted_num", "assess_valid_weight", "assess_first_score"])

    out = base_keys.merge(due_counts, on=["code_module", "code_presentation"], how="left").merge(
        agg, on=list(KEY_COLS), how="left"
    )
    out["assess_n_due"] = out["assess_n_due"].fillna(0).astype(int)
    out["assess_due_weight_sum"] = out["assess_due_weight_sum"].fillna(0.0)
    out["assess_n_submitted"] = out["assess_n_submitted"].fillna(0).astype(int)
    out["assess_n_failed"] = out["assess_n_failed"].fillna(0).astype(int)
    out["assess_n_late"] = out["assess_n_late"].fillna(0).astype(int)
    out["assess_has_score"] = out["assess_mean_score"].notna().astype(int)
    out["assess_n_missed_due"] = np.maximum(out["assess_n_due"] - out["assess_n_submitted"], 0)
    out["assess_submission_rate"] = np.where(
        out["assess_n_due"] > 0,
        np.minimum(out["assess_n_submitted"] / out["assess_n_due"], 1.5),
        0.0,
    )
    out["assess_fail_rate"] = np.where(
        out["assess_n_submitted"] > 0,
        out["assess_n_failed"] / out["assess_n_submitted"],
        0.0,
    )
    out["assess_late_rate"] = np.where(
        out["assess_n_submitted"] > 0,
        out["assess_n_late"] / out["assess_n_submitted"],
        0.0,
    )
    return out


def _build_vle_features(
    base_keys: pd.DataFrame,
    vle: pd.DataFrame,
    student_vle: pd.DataFrame,
    horizon_week: int,
    cutoff_day: int,
) -> pd.DataFrame:
    """Aggregate VLE clickstream logs strictly for date <= cutoff_day."""
    # Filter student_vle to active students and date <= cutoff_day.
    vle_cut = student_vle.loc[student_vle["date"] <= cutoff_day].merge(
        base_keys, on=list(KEY_COLS), how="inner"
    )

    if vle_cut.empty:
        return base_keys.copy()

    # Pre-course engagement (date < 0).
    pre = (
        vle_cut.loc[vle_cut["date"] < 0]
        .groupby(list(KEY_COLS), as_index=False)
        .agg(
            vle_pre_clicks=("sum_click", "sum"),
            vle_pre_active_days=("date", "nunique"),
        )
    )

    # In-course engagement (0 <= date <= cutoff_day).
    in_course = vle_cut.loc[vle_cut["date"] >= 0].copy()

    overall = (
        in_course.groupby(list(KEY_COLS), as_index=False)
        .agg(
            vle_total_clicks=("sum_click", "sum"),
            vle_active_days=("date", "nunique"),
            vle_unique_sites=("id_site", "nunique"),
            vle_first_click_day=("date", "min"),
            vle_last_click_day=("date", "max"),
            vle_max_daily_event_clicks=("sum_click", "max"),
        )
    )

    # Recent windows: last 7 days and last 14 days vs previous 14 days.
    last7 = (
        in_course.loc[in_course["date"] >= cutoff_day - 6]
        .groupby(list(KEY_COLS), as_index=False)
        .agg(
            vle_clicks_last7=("sum_click", "sum"),
            vle_active_days_last7=("date", "nunique"),
        )
    )
    last14 = (
        in_course.loc[in_course["date"] >= cutoff_day - 13]
        .groupby(list(KEY_COLS), as_index=False)
        .agg(
            vle_clicks_last14=("sum_click", "sum"),
            vle_active_days_last14=("date", "nunique"),
        )
    )
    prev14 = (
        in_course.loc[
            (in_course["date"] >= cutoff_day - 27) & (in_course["date"] <= cutoff_day - 14)
        ]
        .groupby(list(KEY_COLS), as_index=False)
        .agg(
            vle_clicks_prev14=("sum_click", "sum"),
            vle_active_days_prev14=("date", "nunique"),
        )
    )

    # Weekly click trajectory across weeks 0 .. horizon_week-1 (day // 7, clipped).
    in_course["week_idx"] = np.minimum(in_course["date"] // 7, horizon_week - 1).astype(int)
    weekly = (
        in_course.groupby([*KEY_COLS, "week_idx"], as_index=False)["sum_click"].sum()
    )
    weekly_pivot = weekly.pivot(
        index=list(KEY_COLS), columns="week_idx", values="sum_click"
    ).reindex(columns=range(horizon_week), fill_value=0.0).fillna(0.0)

    vals = weekly_pivot.to_numpy(dtype=float)
    w_idx = np.arange(horizon_week, dtype=float)
    w_centered = w_idx - w_idx.mean()
    denom = float(np.sum(w_centered**2)) if horizon_week > 1 else 1.0
    slopes = (vals @ w_centered) / denom if horizon_week > 1 else np.zeros(len(vals))
    w_mean = vals.mean(axis=1)
    w_std = vals.std(axis=1)
    active_weeks = (vals > 0).sum(axis=1)

    # Trailing consecutive zero-click weeks right before cutoff_day.
    trailing_zeros = np.zeros(len(vals), dtype=int)
    for idx in range(horizon_week - 1, -1, -1):
        still_zero = (vals[:, idx] == 0) & (trailing_zeros == (horizon_week - 1 - idx))
        trailing_zeros += still_zero.astype(int)

    weekly_stats = pd.DataFrame(
        {
            "vle_weekly_mean": w_mean,
            "vle_weekly_std": w_std,
            "vle_weekly_cv": np.where(w_mean > 0, w_std / (w_mean + 1e-6), 0.0),
            "vle_weekly_slope": slopes,
            "vle_active_weeks": active_weeks,
            "vle_active_weeks_ratio": active_weeks / float(horizon_week),
            "vle_trailing_zero_weeks": trailing_zeros,
        },
        index=weekly_pivot.index,
    ).reset_index()

    # Activity-type breakdown (top categories).
    in_act = in_course.merge(
        vle[["id_site", "code_module", "code_presentation", "activity_type"]],
        on=["id_site", "code_module", "code_presentation"],
        how="left",
    )
    act_counts = (
        in_act.groupby(list(KEY_COLS), as_index=False)["activity_type"]
        .nunique()
        .rename(columns={"activity_type": "vle_unique_activity_types"})
    )
    act_pivot = (
        in_act.loc[in_act["activity_type"].isin(TOP_ACTIVITY_TYPES)]
        .groupby([*KEY_COLS, "activity_type"], as_index=False)["sum_click"]
        .sum()
        .pivot(index=list(KEY_COLS), columns="activity_type", values="sum_click")
        .reindex(columns=TOP_ACTIVITY_TYPES, fill_value=0.0)
        .fillna(0.0)
    )
    act_pivot.columns = [f"vle_act_{c}_clicks" for c in act_pivot.columns]
    act_pivot = act_pivot.reset_index()

    # Merge all VLE components back onto base_keys.
    out = (
        base_keys.merge(pre, on=list(KEY_COLS), how="left")
        .merge(overall, on=list(KEY_COLS), how="left")
        .merge(last7, on=list(KEY_COLS), how="left")
        .merge(last14, on=list(KEY_COLS), how="left")
        .merge(prev14, on=list(KEY_COLS), how="left")
        .merge(weekly_stats, on=list(KEY_COLS), how="left")
        .merge(act_counts, on=list(KEY_COLS), how="left")
        .merge(act_pivot, on=list(KEY_COLS), how="left")
    )

    zero_fill_cols = [
        c
        for c in out.columns
        if c.startswith("vle_")
        and c not in ("vle_first_click_day", "vle_last_click_day", "vle_trailing_zero_weeks")
    ]
    out[zero_fill_cols] = out[zero_fill_cols].fillna(0.0)
    out["vle_trailing_zero_weeks"] = out["vle_trailing_zero_weeks"].fillna(horizon_week).astype(int)
    out["vle_has_any_click"] = (out["vle_total_clicks"] > 0).astype(int)
    out["vle_days_since_last_click"] = np.where(
        out["vle_last_click_day"].notna(),
        cutoff_day - out["vle_last_click_day"],
        float(cutoff_day + 1),
    )
    out["vle_first_click_day"] = out["vle_first_click_day"].fillna(float(cutoff_day + 1))
    out["vle_last_click_day"] = out["vle_last_click_day"].fillna(-1.0)
    out["vle_active_day_ratio"] = out["vle_active_days"] / float(cutoff_day + 1)
    out["vle_clicks_per_active_day"] = np.where(
        out["vle_active_days"] > 0,
        out["vle_total_clicks"] / out["vle_active_days"],
        0.0,
    )
    out["vle_click_ratio_last14_prev14"] = (out["vle_clicks_last14"] + 1.0) / (
        out["vle_clicks_prev14"] + 1.0
    )
    out["vle_click_share_last14"] = out["vle_clicks_last14"] / (out["vle_total_clicks"] + 1.0)

    for act in ("oucontent", "forumng", "quiz", "resource"):
        col = f"vle_act_{act}_clicks"
        if col in out.columns:
            out[f"vle_act_{act}_share"] = out[col] / (out["vle_total_clicks"] + 1.0)

    return out


def _add_peer_relative_features(df: pd.DataFrame) -> pd.DataFrame:
    """Add within-cohort (module + presentation) relative rankings for cross-module transfer.

    Uses only observable behavior up to cutoff_day among active peers in the same offering;
    no labels or future information are accessed.
    """
    out = df.copy()
    group_cols = ["code_module", "code_presentation"]

    for src_col, prefix in (
        ("vle_total_clicks", "rel_clicks"),
        ("vle_active_days", "rel_active_days"),
        ("vle_clicks_last14", "rel_clicks_last14"),
        ("assess_submission_rate", "rel_sub_rate"),
    ):
        grp = out.groupby(group_cols)[src_col]
        mean = grp.transform("mean")
        std = grp.transform("std").replace(0, np.nan).fillna(1.0)
        out[f"{prefix}_zscore"] = ((out[src_col] - mean) / std).clip(-5.0, 5.0)
        out[f"{prefix}_pct"] = grp.rank(pct=True)

    return out


def build_horizon_dataset(
    tables: dict[str, pd.DataFrame], horizon_week: int
) -> pd.DataFrame:
    """Construct complete leakage-free feature table for a given cutoff week."""
    cutoff_day = horizon_week * 7
    base = _build_base_cohort(
        tables["studentInfo"],
        tables["studentRegistration"],
        tables["courses"],
        cutoff_day=cutoff_day,
    )
    base_keys = base[list(KEY_COLS)].copy()

    assess_feats = _build_assessment_features(
        base_keys=base_keys,
        assessments=tables["assessments"],
        student_assessment=tables["studentAssessment"],
        cutoff_day=cutoff_day,
    )
    vle_feats = _build_vle_features(
        base_keys=base_keys,
        vle=tables["vle"],
        student_vle=tables["studentVle"],
        horizon_week=horizon_week,
        cutoff_day=cutoff_day,
    )

    merged = base.merge(assess_feats, on=list(KEY_COLS), how="left", validate="one_to_one").merge(
        vle_feats, on=list(KEY_COLS), how="left", validate="one_to_one"
    )
    merged = _add_peer_relative_features(merged)
    merged["horizon_week"] = horizon_week
    merged["cutoff_day"] = cutoff_day
    return merged


def build_all_horizons(
    raw_dir: Path = DATA_RAW_DIR,
    out_dir: Path = DATA_PROCESSED_DIR,
    horizons: tuple[int, ...] = HORIZON_WEEKS,
) -> dict[int, Path]:
    """Build and save parquet feature tables for all early-warning horizon weeks."""
    ensure_directories()
    out_dir.mkdir(parents=True, exist_ok=True)
    tables = load_raw_tables(raw_dir)

    saved: dict[int, Path] = {}
    for week in horizons:
        df = build_horizon_dataset(tables, horizon_week=week)
        out_path = out_dir / f"oulad_week{week:02d}.parquet"
        temporary = out_path.with_suffix(".parquet.tmp")
        df.to_parquet(temporary, index=False)
        temporary.replace(out_path)
        saved[week] = out_path
        print(
            f"Week {week:2d} (day <= {week*7:3d}): {len(df):6,d} active students, "
            f"{df.shape[1]:3d} cols, at_risk={df['at_risk'].mean():.4f} -> {out_path.name}"
        )
    return saved


if __name__ == "__main__":
    build_all_horizons()
