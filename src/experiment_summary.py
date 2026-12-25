"""Compare a clean rebuild to the approved reference, then write paper-ready tables."""
import argparse
from importlib.metadata import version
import json
import platform

import pandas as pd
from PIL import Image

from src.config import (ARTIFACTS_DIR, DATA_PROCESSED_DIR, DEMO_DIR, FIGURES_DIR,
                        HORIZON_WEEKS, OUTPUT_ROOT, REPORTS_DIR, ROOT_DIR, TABLES_DIR)
from src.data_download import sha256_file, verify_oulad
from src.models import FAMILIES

EXTRA = {"threshold", "accuracy", "balanced_accuracy", "precision", "recall",
         "specificity", "npv", "mcc", "tp", "fp", "tn", "fn"}


def table(stem):
    return pd.read_csv(TABLES_DIR / f"{stem}.csv")


def compare():
    if OUTPUT_ROOT == ROOT_DIR:
        raise ValueError("Verify requires a separate OULAD_OUTPUT_ROOT")
    report = {"csv": {}, "parquet": [], "json": [], "figures": []}
    old = ROOT_DIR / "reports" / "tables"
    if {f.name for f in old.glob("*.csv")} != {f.name for f in TABLES_DIR.glob("*.csv")}:
        raise ValueError("Different sets of result tables")
    for path in sorted(old.glob("*.csv")):
        a, b = pd.read_csv(path), table(path.stem)
        extra = set(b) - set(a)
        if extra - EXTRA:
            raise ValueError(f"Unexpected schema change in {path.name}")
        pd.testing.assert_frame_equal(a, b[a.columns], atol=1e-9, rtol=1e-9, obj=path.name)
        report["csv"][path.name] = dict(rows=len(a), checked=len(a.columns), added=sorted(extra))
    for week in HORIZON_WEEKS:
        paths = [DATA_PROCESSED_DIR / f"oulad_week{week:02d}.parquet"]
        paths.extend(ARTIFACTS_DIR / f"predictions_w{week:02d}_{m}.parquet" for m in FAMILIES)
        for path in paths:
            reference = ROOT_DIR / path.relative_to(OUTPUT_ROOT)
            pd.testing.assert_frame_equal(pd.read_parquet(reference), pd.read_parquet(path),
                                          atol=1e-9, rtol=1e-9, obj=path.name)
            report["parquet"].append(path.name)
    for name in ["summary", *(f"cohort_w{w:02d}" for w in HORIZON_WEEKS)]:
        path = DEMO_DIR / f"{name}.json"
        original = ROOT_DIR / path.relative_to(OUTPUT_ROOT)
        if sha256_file(path) != sha256_file(original):
            raise ValueError(f"Demo packages differ: {name}")
        report["json"].append(path.name)
    for path in sorted(FIGURES_DIR.glob("fig*.png")):
        with Image.open(path) as im, Image.open(ROOT_DIR / path.relative_to(OUTPUT_ROOT)) as ref:
            if im.size != ref.size or im.tobytes() != ref.tobytes() or abs(im.info["dpi"][0]-300) > .1:
                raise ValueError(f"Different figure: {path.name}")
        report["figures"].append(path.name)
    if len(report["figures"]) != 7:
        raise ValueError("Incomplete figure set")
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", action="store_true")
    verify = parser.parse_args().verify
    manifest = json.loads((ARTIFACTS_DIR / "run_manifest.json").read_text("utf8"))
    if manifest["inputs"] != verify_oulad():
        raise ValueError("Inputs changed since training")
    lines = ["# OULAD · Kết quả thực nghiệm", "",
             "Đơn vị dự báo là lượt đăng ký còn hiệu lực tại ngày 28, 56, 84 và 112. "
             "Nhãn dương gồm rớt hoặc rút môn. Mỗi tuần có tập người học khác nhau. "
             "Chọn CatBoost M4 theo AP trung bình của 5 lượt kiểm định tách theo sinh viên năm 2013. "
             "Các chỉ số kiểm thử dùng năm 2014. Ngưỡng mặc định là 0,5. Bảng độ nhạy báo cáo thêm t* học trên 2013. AP là Average Precision.", ""]
    if verify:
        result = compare()
        lines.extend(["## Kiểm tra tái lập", "",
            f"Đã huấn luyện lại từ 7 CSV trên cùng máy với {manifest['workers']} tiến trình. "
            f"Khớp {len(result['csv'])} bảng trên toàn bộ cột đã có, 4 bảng đặc trưng, "
            f"{len(FAMILIES)*len(HORIZON_WEEKS)} bảng dự đoán, 5 JSON demo theo từng byte và 7 PNG theo từng điểm ảnh. "
            "Sai số tuyệt đối và tương đối cho số thực đều đặt ở 1e-9. "
            "Xem từng bảng và số cột đã kiểm tra trong tệp đối chiếu. "
            "Chưa kiểm chứng trên máy khác. [Chi tiết đối chiếu](reproduction.json).", ""])
        manifest["comparison"] = result
    libraries = ["numpy", "pandas", "pyarrow", "scikit-learn", "catboost", "lightgbm",
                 "xgboost", "matplotlib", "starlette", "uvicorn"]
    manifest["packages"] = {key: version(key) for key in libraries}
    manifest["platform"] = platform.platform()
    discussion = ROOT_DIR / "paper" / "discussion.md"
    if verify and discussion.exists():
        # Keep the report and its relative links usable in the isolated replay directory.
        destination = OUTPUT_ROOT / "paper" / discussion.name
        destination.parent.mkdir(exist_ok=True)
        destination.write_bytes(discussion.read_bytes())
    lines += ["Chạy lại bằng `python -m src.run_all --verify` sau khi có kết quả gốc và JSON demo. "
              "Xem [báo cáo tương tác](benchmark.html) để đổi tuần, mô hình và ngân sách.", ""]
    if (OUTPUT_ROOT / "paper" / "discussion.md").exists():
        lines += ["[Thảo luận kết quả và giới hạn](../paper/discussion.md)", ""]
    def section(name, stem, cols, query=None, n=None):
        df = table(stem)
        if query:
            df = df.query(query)
        if n:
            df = df.head(n)
        lines.extend(["## " + name, "", df[cols.split()].to_markdown(index=False, floatfmt=".4f"),
                      "", f"[Dữ liệu đầy đủ](tables/{stem}.csv)", ""])
    section("Dữ liệu", "audit_table_overview", "table rows cols")
    section("Kết quả chính", "main_temporal_results",
            "week model n_train n_samples cv_pr_auc accuracy precision recall f1 pr_auc roc_auc brier ece precision_at_20 recall_at_20")
    section("Khoảng tin cậy 95% · 300 lần lấy mẫu theo sinh viên", "temporal_bootstrap_ci",
            "week metric estimate ci_lower ci_upper")
    section("Chuyển giao theo thời gian", "temporal_subgroups_ccc_overlap",
            "week subgroup n_samples pos_rate accuracy pr_auc roc_auc recall_at_20", "selected")
    section("PCA và số cụm", "clustering_k_selection", "week k silhouette pca_explained_var", "selected")
    for w in HORIZON_WEEKS:
        section(f"Cụm tuần {w}", f"clustering_profiles_w{w:02d}",
                "split profile n_enrollments at_risk_rate mean_active_days mean_sub_rate")
    section("Ablation CatBoost", "ablation_results", "week stage pr_auc delta_pr_auc recall_at_20", "model=='CatBoost'")
    section("LOMO · trung bình đều bảy môn", "lomo_macro", "week stage pr_auc delta_pr_auc brier delta_brier recall_at_20", "model=='CatBoost'")
    section("LOMO · giữ lại GGG", "lomo_results", "week stage pr_auc brier recall_at_20", "model=='CatBoost' and held_out=='GGG'")
    section("LOMO · độ chính xác xác suất theo môn", "lomo_results",
            "week held_out pr_auc delta_pr_auc brier delta_brier", "model=='CatBoost' and stage=='M4'")
    section("Độ nhạy thứ hạng sau chọn tham số theo AP trên 2013", "tuning_temporal_results",
            "week model params cv_base cv_tuned base_ap pr_auc delta_ap rank_base_ap rank_pr_auc")
    section("Ngưỡng tối đa F1 ngoài mẫu 2013", "sensitivity_withdrawn_and_leakage",
            "week target threshold_oof f1 f1_at_t_star precision_at_t_star recall_at_t_star flagged_at_05 flagged_at_t_star",
            "scenario in ['active','withdrawn_only']")
    section("Hiệu chuẩn trên dự đoán ngoài mẫu 2013", "calibration_comparison", "week method brier ece")
    section("Độ nhạy", "sensitivity_withdrawn_and_leakage",
            "week scenario n_samples pos_rate pr_auc roc_auc recall_at_20")
    lines += ["OULAD thiếu ngày công bố điểm. Kịch bản TMA trễ 7 ngày tính từ mốc muộn hơn giữa ngày nộp và hạn bài. "
              "Giữ người đã rút làm thay đổi cả tập đánh giá và tỷ lệ ca dương. "
              "LOMO dùng cả hai năm, loại người học trùng giữa môn giữ lại và sáu môn còn lại.", "",
              "Các bảng sau dùng một suất mỗi sinh viên trong từng đợt. Điểm là xác suất cao nhất, "
              "nhãn dương khi có bất kỳ môn nào rớt hoặc rút. Mỗi lần điều chỉnh một thuộc tính. "
              "Chênh lệch là cực đại trừ cực tiểu. Các α là thí nghiệm hồi cứu, chưa chọn chính sách triển khai.", ""]
    section("Sức chứa", "capacity_curves", "week budget n flagged precision recall", "budget in [.15,.2]")
    for suffix, title in [("", "Suất theo nguy cơ 2013"), ("_dp", "Suất theo quy mô")]:
        section(title, "fairness_pareto_curve" + suffix,
                "week attribute alpha overall_recall equal_opportunity_diff demographic_parity_diff",
                "budget==.2 and alpha in [0,1]")
    section("Độ nhạy với nhóm nhỏ · ngân sách 20%", "fairness_group_sensitivity",
            "week attribute alpha tpr_gap_all tpr_gap_min_n weighted_tpr_sd n_excluded",
            "week in [8,12] and budget==.20 and alpha in [0,1]")
    section("SHAP · log-odds tuyệt đối trung bình", "shap_top_features_w04_w12",
            "week feature mean_abs_shap", "rank<=12")
    section("Sai số ở ngân sách 20%", "error_analysis_summary",
            "week outcome n mean_risk median_recent_clicks mean_submission_rate")
    lines += ["[Bốn ca SHAP](tables/case_studies_shap.csv). SHAP giải thích mô hình, không suy ra hiệu quả can thiệp.", "",
              "## Danh mục bảng", ""]
    lines += [f"- [{path.stem}](tables/{path.name})" for path in sorted(TABLES_DIR.glob("*.csv"))]
    (REPORTS_DIR / "experiment_summary.md").write_text("\n".join(lines) + "\n", "utf8")
    (REPORTS_DIR / "reproduction.json").write_text(json.dumps(manifest, indent=2), "utf8")
    print("Experiment summary ready", REPORTS_DIR)


if __name__ == "__main__":
    main()
