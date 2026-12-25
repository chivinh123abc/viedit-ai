"""Cross-check aggregate results, then generate an offline comparison page."""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from src.config import ARTIFACTS_DIR, HORIZON_WEEKS, KEY_COLS, REPORTS_DIR, TABLES_DIR
from src.models import FAMILIES, columns_for, estimator
from src.train_eval import evaluate, temporal_data


def table(name):
    return pd.read_csv(TABLES_DIR / f"{name}.csv")


def check_grid(df, **columns):
    expected = pd.MultiIndex.from_product(columns.values(), names=list(columns))
    actual = pd.MultiIndex.from_frame(df[list(columns)])
    if not actual.is_unique or len(actual) != len(expected) or len(expected.difference(actual)):
        raise ValueError(f"Incorrect grid: {list(columns)}")
    if "pr_auc" in df and not df.pr_auc.between(0, 1).all():
        raise ValueError("Invalid average precision")


def check_predictions(main, profiles, groups):
    cv = table("temporal_cv_2013")
    check_grid(cv, week=HORIZON_WEEKS, model=FAMILIES, fold=range(1, 6))
    audit = table("audit_horizon_cohorts")
    for week in HORIZON_WEEKS:
        train, test = temporal_data(week)
        majority = int(train.at_risk.mean() >= 0.5)
        main.loc[main.week == week, "majority_accuracy"] = test.at_risk.eq(majority).mean()
        counts = audit[audit.horizon_week == week].set_index("split")
        for split, frame in (("train_2013", train), ("test_2014", test)):
            p = profiles[(profiles.week == week) & (profiles.split == split)]
            if not (len(frame) == p.n_enrollments.sum() == counts.loc[split, "active_students"]):
                raise ValueError("Population mismatch")
            if p.at_risk_count.sum() != frame.at_risk.sum():
                raise ValueError("Positive count mismatch")
        chosen = cv[cv.week == week].groupby("model").pr_auc.mean().idxmax()
        if main.loc[(main.week == week) & main.selected, "model"].tolist() != [chosen]:
            raise ValueError("Model selection mismatch")
        for row in main.loc[main.week == week].itertuples():
            pred = pd.read_parquet(ARTIFACTS_DIR / f"predictions_w{week:02d}_{row.model}.parquet")
            keys = [*KEY_COLS, "at_risk"]
            pd.testing.assert_frame_equal(test[keys].reset_index(drop=True), pred[keys])
            if row.selected:
                fitted = joblib.load(ARTIFACTS_DIR / f"model_week{week:02d}.joblib")
                for key, expected in model_settings()[chosen].items():
                    if chosen == "CatBoost" and fitted[-1].get_params()["random_seed" if key == "seed" else key] != expected:
                        raise ValueError("Saved CatBoost configuration mismatch")
                scores = fitted.predict_proba(test[columns_for(test, "M4")])[:, 1]
                np.testing.assert_allclose(scores, pred.probability, atol=1e-10)
            for metric, value in evaluate(test, pred.probability.to_numpy()).items():
                np.testing.assert_allclose(value, getattr(row, metric), atol=1e-10)
            part = groups[(groups.week == week) & (groups.model == row.model)]
            if part.loc[part.subgroup.isin(["seen", "CCC"]), "n_samples"].sum() != len(test):
                raise ValueError("Incomplete module partition")


def model_settings():
    """Report the benchmark factory settings and verify the persisted M4 dimensions."""
    keys = {
        "LR": ("alpha" if "alpha" in estimator("LR").get_params() else "C", "solver", "max_iter"),
        "DT": ("criterion", "max_depth", "min_samples_leaf"),
        "RF": ("n_estimators", "max_features", "min_samples_leaf"),
        "SVM": ("C", "dual", "max_iter"),
        "LightGBM": ("n_estimators", "learning_rate", "num_leaves"),
        "XGBoost": ("n_estimators", "max_depth", "learning_rate", "tree_method", "eval_metric"),
        "CatBoost": ("iterations", "learning_rate", "depth"),
        "MLP": ("hidden_layer_sizes", "activation", "solver", "alpha", "learning_rate_init", "max_iter", "n_iter_no_change"),
    }
    settings = {}
    for family in FAMILIES:
        params = estimator(family).get_params()
        settings[family] = {key: params[key] for key in keys[family]}
        settings[family]["seed"] = params.get("random_state", params.get("random_seed"))
    settings["SVM"]["calibration"] = "sigmoid, GroupKFold(3)"
    settings["LR"]["regularization"] = "L2"
    settings["MLP"]["validation"] = "20% nhóm sinh viên, chọn vòng theo AP"
    return settings


def main():
    grid = dict(week=HORIZON_WEEKS, model=FAMILIES)
    tables = {
        "main": table("main_temporal_results"),
        "groups": table("temporal_subgroups_ccc_overlap"),
        "capacity": table("advisor_capacity_by_term"),
        "profiles": pd.concat([table(f"clustering_profiles_w{w:02d}") for w in HORIZON_WEEKS]),
        "selection": table("clustering_k_selection"),
        "intervals": table("temporal_bootstrap_ci"),
        "ablation": table("ablation_results"),
        "lomo": table("lomo_results"),
        "macro": table("lomo_macro"),
        "calibration": table("calibration_comparison"),
        "sensitivity": table("sensitivity_withdrawn_and_leakage"),
        "curves": table("fairness_pareto_curve"),
        "detail": table("fairness_audit_detail"),
        "tuning": table("tuning_temporal_results"),
        "stability": table("fairness_group_sensitivity"),
        "errors": table("error_analysis_summary"),
        "examples": table("case_studies_shap"),
    }
    check_grid(tables["main"], **grid)
    check_grid(tables["tuning"], week=[8, 12], model=["LR", "CatBoost", "LightGBM", "XGBoost"])
    check_grid(tables["stability"], week=HORIZON_WEEKS, budget=[.15, .20],
               attribute=["imd_band", "age_band", "gender", "disability", "highest_education"],
               alpha=[0, .25, .50, .75, 1])
    thresholds = tables["sensitivity"].query("scenario in ['active','withdrawn_only']")
    for field in ("threshold_oof", "f1", "f1_at_t_star", "precision_at_t_star", "recall_at_t_star"):
        if not thresholds[field].between(0, 1).all():
            raise ValueError(field)
    check_grid(tables["calibration"], week=HORIZON_WEEKS, method=["Raw", "Platt", "Isotonic"])
    check_grid(tables["sensitivity"], week=HORIZON_WEEKS, scenario=[
        "active", "withdrawn_only", "tma_7d", "unfiltered", "unfiltered_on_active"])
    check_grid(tables["curves"], week=HORIZON_WEEKS, budget=[.15, .20],
               attribute=["imd_band", "age_band", "gender", "disability", "highest_education"],
               alpha=[0, .25, .50, .75, 1])
    check_grid(tables["examples"], week=[4, 12], outcome=["FP", "FN"])
    check_grid(tables["errors"], week=[4, 12], outcome=["TP", "TN", "FP", "FN"])
    check_grid(tables["groups"], **grid, subgroup=["all", "seen", "CCC", "zero_overlap"])
    check_grid(tables["ablation"], **grid, stage=["M1", "M2", "M3", "M4", "M5"])
    check_grid(tables["lomo"], **grid, stage=["M3", "M4"],
               held_out=["AAA", "BBB", "CCC", "DDD", "EEE", "FFF", "GGG"])
    check_grid(tables["capacity"], **grid, term=["2014B", "2014J"], capacity_frac=[0.15, 0.20])
    check_predictions(tables["main"], tables["profiles"], tables["groups"])
    baseline = tables["main"].set_index(["week", "model"]).sort_index()
    m4 = tables["ablation"].query("stage == 'M4'").set_index(["week", "model"]).sort_index()
    np.testing.assert_allclose(baseline.pr_auc, m4.pr_auc)
    data = {key: json.loads(df.to_json(orient="records", double_precision=9)) for key, df in tables.items()}
    data["settings"] = model_settings()
    template = Path(__file__).with_name("benchmark.html").read_text(encoding="utf8")
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False).replace("<", r"\u003c")
    report = template.replace("/*RESULTS*/", payload)
    (REPORTS_DIR / "benchmark.html").write_text(report, encoding="utf8")
    print("All checks passed.", {key: len(value) for key, value in data.items()})


if __name__ == "__main__":
    main()
