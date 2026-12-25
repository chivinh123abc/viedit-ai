"""Compact, matched-budget tuning experiment. All choices precede 2014 scoring."""
import argparse
from itertools import product
import json

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score
from sklearn.model_selection import GroupKFold

from src.config import TABLES_DIR
from src.models import estimator, fit_predict
from src.train_eval import evaluate, save_rows, temporal_data

WEEKS = (8, 12)
SEARCH = ("LR", "LightGBM", "XGBoost", "CatBoost")


def candidates(name):
    """Six candidates per family. Candidate 0 always reproduces the reference."""
    if name == "LR":
        use_alpha = "alpha" in estimator(name).get_params()
        return [{"alpha": a} if use_alpha else {"C": 1/a} for a in (1., .01, .1, 10., 100., 1000.)]
    depth, values = {"LightGBM": ("num_leaves", (23, 12, 40)),
                     "XGBoost": ("max_depth", (5, 3, 7)),
                     "CatBoost": ("depth", (6, 4, 8))}[name]
    trees = "iterations" if name == "CatBoost" else "n_estimators"
    return [{trees: n, depth: d} for n, d in product((120, 240), values)]


def trial(train, week, name, index, params):
    rows = []
    for fold, (a, b) in enumerate(GroupKFold(5).split(train, groups=train.id_student), 1):
        fit, valid = train.iloc[a], train.iloc[b]
        if not set(fit.id_student).isdisjoint(valid.id_student):
            raise ValueError("Student overlap in CV")
        _, scores = fit_predict(name, fit, valid, params=params)
        rows.append(dict(week=week, model=name, candidate=index, params=json.dumps(params, sort_keys=True),
                         fold=fold, n_train=len(a), n_val=len(b),
                         pr_auc=average_precision_score(valid.at_risk, scores)))
    return rows


def select(cv):
    keys = ["week", "model"]
    result = cv.groupby(keys + ["candidate", "params"], as_index=False).agg(
        cv_ap=("pr_auc", "mean"), fold_sd=("pr_auc", "std"), n_folds=("fold", "nunique"))
    if not result.n_folds.eq(5).all() or cv.duplicated(keys + ["candidate", "fold"]).any():
        raise ValueError("Invalid folds")
    # Prefer the reference on exact ties, then the earlier declared setting.
    result = result.sort_values(keys + ["cv_ap", "candidate"], ascending=[True, True, False, True])
    result["selected"] = ~result.duplicated(keys)
    return result


def run(workers):
    training = {week: temporal_data(week)[0] for week in WEEKS}
    with joblib.parallel_config(backend="loky", n_jobs=workers, inner_max_num_threads=1):
        batches = joblib.Parallel(verbose=5)(
            joblib.delayed(trial)(training[w], w, model, i, params)
            for w, model in product(WEEKS, SEARCH)
            for i, params in enumerate(candidates(model)))
    cv = pd.DataFrame([r for batch in batches for r in batch])
    reference = pd.read_csv(TABLES_DIR / "temporal_cv_2013.csv")
    matched = cv[cv.candidate == 0].merge(reference, on=["week", "model", "fold"], validate="one_to_one")
    if len(matched) != 40:
        raise ValueError("Missing baseline folds")
    np.testing.assert_allclose(matched.pr_auc_x, matched.pr_auc_y, atol=1e-9, rtol=1e-9)
    grid = select(cv)
    save_rows(cv, "tuning_folds_2013.csv")
    save_rows(grid, "tuning_grid_2013.csv")

    # 2014 labels are only used after the eight winning settings have been frozen.
    reference = pd.read_csv(TABLES_DIR / "main_temporal_results.csv").set_index(["week", "model"])
    rows = []
    for r in grid[grid.selected].itertuples():
        train, test = temporal_data(r.week)
        _, p = fit_predict(r.model, train, test, params=json.loads(r.params))
        result = evaluate(test, p)
        ref = reference.loc[(r.week, r.model)]
        rows.append(dict(week=r.week, model=r.model, candidate=r.candidate, params=r.params,
                         cv_base=ref.cv_pr_auc, cv_tuned=r.cv_ap, cv_delta=r.cv_ap-ref.cv_pr_auc,
                         base_ap=ref.pr_auc, delta_ap=result["pr_auc"]-ref.pr_auc,
                         base_brier=ref.brier, **result))
    out = pd.DataFrame(rows)
    for metric in ["cv_base", "cv_tuned", "base_ap", "pr_auc"]:
        out["rank_" + metric] = out.groupby("week")[metric].rank(ascending=False, method="min").astype(int)
    save_rows(out, "tuning_temporal_results.csv")
    print(out[["week", "model", "params", "cv_tuned", "pr_auc", "delta_ap"]].to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=4)
    run(parser.parse_args().workers)
