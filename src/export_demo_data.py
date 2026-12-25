"""Build local-only advisor snapshots from the frozen M4 artifacts."""
import json

import joblib
import numpy as np
import pandas as pd

from src.config import ARTIFACTS_DIR, DATA_RAW_DIR, DEMO_DIR, HORIZON_WEEKS, TABLES_DIR
from src.explainability import contributions
from src.fairness_study import ATTRS, people
from src.sensitivity_calibration import selected_data

LABELS = dict(
    gender="Giới tính", region="Khu vực", highest_education="Trình độ học vấn",
    age_band="Nhóm tuổi", imd_band="Phân vị IMD", disability="Tình trạng khuyết tật",
    studied_credits="Tín chỉ đăng ký", num_of_prev_attempts="Số lần học lại",
    date_registration="Thời điểm đăng ký", is_late_registration="Đăng ký muộn",
    module_presentation_length="Độ dài học phần", presentation_term="Đợt khai giảng",
    assess_n_due="Số bài đến hạn", assess_due_weight_sum="Trọng số bài đến hạn",
    assess_n_submitted="Số bài đã nộp", assess_mean_score="Điểm trung bình",
    assess_min_score="Điểm thấp nhất", assess_max_score="Điểm cao nhất",
    assess_std_score="Độ phân tán điểm", assess_last_score="Điểm bài gần nhất",
    assess_n_failed="Số bài dưới 40 điểm", assess_n_late="Số lần nộp muộn",
    assess_mean_days_before_due="Thời gian nộp sớm trung bình",
    assess_min_days_before_due="Khoảng cách ngắn nhất tới hạn nộp",
    assess_weighted_score="Điểm có trọng số", assess_score_trend="Xu hướng điểm",
    assess_has_score="Tình trạng có điểm", assess_n_missed_due="Số bài quá hạn chưa nộp",
    assess_submission_rate="Tỷ lệ nộp bài", assess_fail_rate="Tỷ lệ bài dưới 40 điểm",
    assess_late_rate="Tỷ lệ nộp trễ", vle_pre_clicks="Lượt nhấp trước kỳ",
    vle_pre_active_days="Ngày hoạt động trước kỳ", vle_total_clicks="Tổng lượt nhấp",
    vle_active_days="Số ngày hoạt động", vle_unique_sites="Số tài nguyên đã dùng",
    vle_first_click_day="Ngày tương tác đầu tiên", vle_last_click_day="Ngày tương tác gần nhất",
    vle_max_daily_event_clicks="Lượt nhấp cao nhất mỗi sự kiện",
    vle_weekly_mean="Tương tác trung bình tuần", vle_weekly_std="Độ phân tán tương tác tuần",
    vle_weekly_cv="Mức biến động theo tuần", vle_weekly_slope="Xu hướng hoạt động tuần",
    vle_active_weeks="Số tuần có hoạt động", vle_active_weeks_ratio="Tỷ lệ tuần hoạt động",
    vle_trailing_zero_weeks="Chuỗi tuần không tương tác", vle_unique_activity_types="Số loại hoạt động",
    vle_has_any_click="Tình trạng tương tác", vle_days_since_last_click="Số ngày không tương tác",
    vle_active_day_ratio="Tỷ lệ ngày hoạt động", vle_clicks_per_active_day="Lượt nhấp mỗi ngày hoạt động",
    vle_click_ratio_last14_prev14="Thay đổi giữa hai kỳ 14 ngày",
    vle_click_share_last14="Tỷ trọng tương tác 14 ngày qua",
)
for key, title in dict(last7="7 ngày qua", last14="14 ngày qua", prev14="14 ngày trước đó").items():
    LABELS["vle_clicks_" + key] = "Lượt nhấp " + title
    LABELS["vle_active_days_" + key] = "Số ngày hoạt động trong " + title
for key, title in dict(oucontent="học liệu", forumng="diễn đàn", quiz="trắc nghiệm",
                       subpage="trang con", resource="tài liệu", homepage="trang chủ",
                       url="liên kết", ouwiki="wiki").items():
    LABELS[f"vle_act_{key}_clicks"] = "Lượt nhấp vào " + title
    LABELS[f"vle_act_{key}_share"] = "Tỷ trọng truy cập " + title
for key, title in dict(clicks="lượt nhấp", active_days="ngày hoạt động",
                       clicks_last14="lượt nhấp 14 ngày", sub_rate="tỷ lệ nộp bài").items():
    LABELS[f"rel_{key}_zscore"] = "Độ lệch " + title + " so với lớp"
    LABELS[f"rel_{key}_pct"] = "Phân vị " + title + " trong lớp"


def top_five(effects):
    keys = effects.columns.tolist()
    if set(keys) - LABELS.keys():
        raise ValueError(set(keys) - LABELS.keys())
    matrix = effects.to_numpy()
    order = np.argsort(-np.abs(matrix), axis=1, kind="stable")[:, :5]
    return [[[keys[j], round(float(row[j]), 7)] for j in indices]
            for row, indices in zip(matrix, order)]


def write(name, payload):
    path = DEMO_DIR / (name + ".json")
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"schema": 1, **payload}, ensure_ascii=False, allow_nan=False,
                              separators=(",", ":")), encoding="utf8")
    tmp.replace(path)
    print(path.name, path.stat().st_size)


def export_week(week, aliases):
    train, test, p = selected_data(week)
    ref, students = people(train), people(test, p)
    rates = {attr: ref.groupby(attr).at_risk.mean().to_dict() for attr in ATTRS}
    effects, _ = contributions(week, test, p)
    reasons = top_five(effects)
    clusterer = joblib.load(ARTIFACTS_DIR / f"cluster_week{week:02d}.joblib")
    labels = clusterer.transform_features(test).unsup_cluster_id
    profiles = pd.read_csv(TABLES_DIR / f"clustering_profiles_w{week:02d}.csv")
    profiles = profiles[profiles.split == "train_2013"].set_index("cluster").profile
    courses = {}
    for i, row in enumerate(test.itertuples()):
        item = dict(module=row.code_module, score=float(p[i]), y=row.at_risk,
                    cluster=profiles.loc[labels.iloc[i]], clicks=int(row.vle_clicks_last14),
                    days=int(row.vle_days_since_last_click), submitted=int(row.assess_n_submitted),
                    due=int(row.assess_n_due), reasons=reasons[i])
        courses.setdefault((row.code_presentation, row.id_student), []).append(item)
    records = []
    for row in students.itertuples():
        items = courses[row.code_presentation, row.id_student]
        if max(c["score"] for c in items) != row.score or max(c["y"] for c in items) != row.at_risk:
            raise ValueError("Course aggregation changed")
        records.append(dict(id=aliases[row.id_student], term=row.code_presentation,
                            groups={k: getattr(row, k) for k in ATTRS}, courses=items))
    write(f"cohort_w{week:02d}", dict(week=week, group_base_rates=rates, students=records))


def main():
    DEMO_DIR.mkdir(exist_ok=True, parents=True)
    ids = pd.read_csv(DATA_RAW_DIR / "studentInfo.csv", usecols=["id_student"]).id_student.unique()
    aliases = {key: f"SV-{j:05d}" for j, key in enumerate(np.random.default_rng(42).permutation(ids), 1)}
    for week in HORIZON_WEEKS:
        export_week(week, aliases)
    names = dict(tuning="tuning_temporal_results", stability="fairness_group_sensitivity",
                 main="main_temporal_results", ablation="ablation_results", lomo="lomo_results",
                 calibration="calibration_comparison", fairness="fairness_pareto_curve",
                 parity="fairness_pareto_curve_dp", selection="clustering_k_selection",
                 transfer="temporal_subgroups_ccc_overlap", sensitivity="sensitivity_withdrawn_and_leakage")
    # Whitelist fields rather than exposing incidental columns added by future runs.
    metrics = "week model pr_auc roc_auc recall_at_20 precision_at_20"
    fields = dict(tuning="week model cv_base cv_tuned base_ap pr_auc rank_base_ap rank_pr_auc",
                  stability="week attribute alpha budget tpr_gap_min_n weighted_tpr_sd excluded_groups",
                  main=metrics + " accuracy f1 ece brier n_samples selected",
                  ablation=metrics + " stage delta_pr_auc", lomo=metrics + " stage held_out delta_pr_auc delta_brier brier",
                  transfer=metrics + " subgroup pos_rate", sensitivity=metrics + " scenario target threshold_oof f1 f1_at_t_star flagged_at_05 flagged_at_t_star",
                  calibration="week method ece brier", selection="week k silhouette pca_explained_var selected")
    fields["fairness"] = fields["parity"] = ("week attribute alpha budget overall_recall "
        "overall_precision equal_opportunity_diff demographic_parity_diff pareto")
    def records(name, key=None):
        columns = fields.get(key, "week split profile cluster n_enrollments at_risk_rate")
        frame = pd.read_csv(TABLES_DIR / (name + ".csv"))[columns.split()]
        return json.loads(frame.to_json(orient="records"))
    write("summary", dict(labels=LABELS, profiles=[r for w in HORIZON_WEEKS
          for r in records(f"clustering_profiles_w{w:02d}")], **{k: records(v,k) for k,v in names.items()}))


if __name__ == "__main__":
    main()
