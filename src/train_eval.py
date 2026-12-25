"""Temporal evaluation. Model selection uses only 2013 group validation."""
import argparse

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score
from sklearn.model_selection import GroupKFold

from src.clustering_analysis import load_week
from src.config import (
    ARTIFACTS_DIR, DATA_RAW_DIR, HORIZON_WEEKS, KEY_COLS, RANDOM_SEED, TABLES_DIR,
    TRAIN_PRESENTATIONS, ensure_directories,
)
from src.metrics import bootstrap_ci, capacity_metrics, evaluate_predictions
from src.models import FAMILIES, fit_predict


def temporal_data(week):
    # Stable randomized order to break ties without favoring the first course in the CSV.
    data = load_week(week).sample(frac=1, random_state=RANDOM_SEED).reset_index(drop=True)
    return data[data.split == "train_2013"], data[data.split == "test_2014"]


def evaluate(frame, probability):
    results = evaluate_predictions(frame.at_risk, probability)
    results["n_students"] = frame.id_student.nunique()
    results["n_positive"] = int(frame.at_risk.sum())
    return results


def advisor_capacity(test, probability):
    """One slot per person within a presentation, using the largest module risk."""
    scores = test[["code_presentation", "id_student", "at_risk"]].assign(score=probability)
    people = scores.groupby(["code_presentation", "id_student"], sort=False).max().reset_index()
    rows = []
    for term, group in people.groupby("code_presentation"):
        for budget in (0.15, 0.20):
            metrics = capacity_metrics(group.at_risk, group.score, budget)
            rows.append(dict(term=term, students=len(group), positives=int(group.at_risk.sum()), **metrics))
    return rows


def cross_validate(week, name):
    train, _ = temporal_data(week)
    folds = GroupKFold(5).split(train, groups=train.id_student)
    rows = []
    for fold, (fit, val) in enumerate(folds, 1):
        left, right = train.iloc[fit], train.iloc[val]
        _, probs = fit_predict(name, left, right)
        rows.append(dict(week=week, model=name, fold=fold, n_train=len(left), n_val=len(right),
                         pr_auc=average_precision_score(right.at_risk, probs)))
    return rows


def temporal_masks(train, test):
    """Define evaluation populations identically for fitting and replay."""
    info = pd.read_csv(DATA_RAW_DIR / "studentInfo.csv", usecols=["id_student", "code_presentation"])
    earlier_ids = info.loc[info.code_presentation.isin(TRAIN_PRESENTATIONS), "id_student"]
    masks = {
        "all": np.ones(len(test), dtype=bool),
        "seen": test.code_module.isin(train.code_module),
        "CCC": test.code_module.eq("CCC"),
        "zero_overlap": ~test.id_student.isin(earlier_ids),
    }
    if not np.array_equal(masks["seen"], ~masks["CCC"]):
        raise ValueError("Expected CCC as the sole unseen module")
    return masks


def test_family(week, name, selected):
    train, test = temporal_data(week)
    model, prob = fit_predict(name, train, test)
    masks = temporal_masks(train, test)
    meta = dict(week=week, model=name, selected=selected, n_train=len(train))
    if name == "MLP":
        meta["selected_epochs"] = model[-1].selected_epochs_
    results = [dict(**meta, subgroup=key, **evaluate(test.loc[mask], prob[mask]))
               for key, mask in masks.items()]
    predictions = test[[*KEY_COLS, "at_risk"]].assign(probability=prob)
    predictions.to_parquet(ARTIFACTS_DIR / f"predictions_w{week:02d}_{name}.parquet", index=False)
    capacity = [dict(**meta, **row) for row in advisor_capacity(test, prob)]
    intervals = []
    if selected:
        joblib.dump(model, ARTIFACTS_DIR / f"model_week{week:02d}.joblib", compress=3)
        ci = bootstrap_ci(test.at_risk, prob, groups=test.id_student)
        for key, (low, high) in ci.items():
            metric = key.removesuffix("_ci95")
            intervals.append(dict(**meta, metric=metric, estimate=results[0][metric],
                                  ci_lower=low, ci_upper=high, repeats=300))
    return results, capacity, intervals


def save_rows(rows, filename):
    path = TABLES_DIR / filename
    tmp = path.with_suffix(".tmp")
    pd.DataFrame(rows).to_csv(tmp, index=False)
    tmp.replace(path)


def run(workers):
    ensure_directories()
    tasks = [(w, name) for w in HORIZON_WEEKS for name in FAMILIES]
    with joblib.parallel_config(backend="loky", n_jobs=workers, inner_max_num_threads=1):
        cv_rows = joblib.Parallel(verbose=5)(
            joblib.delayed(cross_validate)(*task) for task in tasks
        )
        cv = pd.DataFrame([row for group in cv_rows for row in group])
        save_rows(cv, "temporal_cv_2013.csv")
        ap = cv.groupby(["week", "model"]).pr_auc.mean().unstack()
        best = ap.idxmax(axis=1)
        print("Selected on 2013:", best.to_dict(), flush=True)
        outputs = joblib.Parallel(verbose=5)(
            joblib.delayed(test_family)(week, name, name == best[week]) for week, name in tasks
        )
    rows = [row for results, _, _ in outputs for row in results]
    for row in rows:
        row["cv_pr_auc"] = ap.loc[row["week"], row["model"]]
    save_rows(rows, "temporal_subgroups_ccc_overlap.csv")
    save_rows([row for row in rows if row["subgroup"] == "all"], "main_temporal_results.csv")
    save_rows([row for _, capacity, _ in outputs for row in capacity], "advisor_capacity_by_term.csv")
    save_rows([row for _, _, ci in outputs for row in ci], "temporal_bootstrap_ci.csv")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=4)
    run(parser.parse_args().workers)
