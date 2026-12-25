"""Feature ablations on the temporal split and student-disjoint cross-module tests."""
import argparse

import joblib
import pandas as pd

from src.clustering_analysis import load_week
from src.config import ARTIFACTS_DIR, HORIZON_WEEKS, KEY_COLS, RANDOM_SEED, TABLES_DIR
from src.features import _add_peer_relative_features
from src.models import FAMILIES, STAGES, fit_predict
from src.train_eval import evaluate, save_rows, temporal_data


def lomo_partition(frame, module):
    """Hold out all offerings of a module and purge its students from the six others."""
    test = frame.loc[frame.code_module == module]
    others = frame.loc[frame.code_module != module]
    train = others.loc[~others.id_student.isin(test.id_student)]
    if test.empty or train.empty:
        raise ValueError(f"Empty split for {module}")
    # Recompute the ranks because purging also removed some classmates.
    return _add_peer_relative_features(train), test, len(others) - len(train)


def evaluate_module(week, module):
    frame = load_week(week).sample(frac=1, random_state=RANDOM_SEED)
    train, test, purged = lomo_partition(frame, module)
    if train.code_module.nunique() != 6 or set(train.id_student) & set(test.id_student):
        raise ValueError("Invalid student-disjoint leave-one-module-out split")
    rows = []
    for name in FAMILIES:
        for stage in ("M3", "M4"):
            _, prob = fit_predict(name, train, test, stage)
            rows.append(dict(week=week, held_out=module, model=name, stage=stage,
                             n_train=len(train), n_purged=purged, **evaluate(test, prob)))
    return rows


def evaluate_stages(week, name, k):
    train, test = temporal_data(week)
    results = []
    for stage in STAGES:
        if stage == "M4":
            # Use exactly the same probabilities as the main temporal table.
            predictions = pd.read_parquet(ARTIFACTS_DIR / f"predictions_w{week:02d}_{name}.parquet")
            keys = [*KEY_COLS, "at_risk"]
            pd.testing.assert_frame_equal(test[keys].reset_index(drop=True), predictions[keys])
            prob = predictions.probability.to_numpy()
        else:
            _, prob = fit_predict(name, train, test, stage, k if stage == "M5" else None)
        results.append(dict(week=week, model=name, stage=stage, **evaluate(test, prob)))
    return results


def add_deltas(groups):
    df = pd.DataFrame([row for group in groups for row in group])
    keys = ["week", "model"]
    if "held_out" in df:
        keys.append("held_out")
    df = df.sort_values(keys + ["stage"])
    for metric in ("pr_auc", "recall_at_20", "brier"):
        df["delta_" + metric] = df.groupby(keys)[metric].diff()
    return df


def run(workers, study):
    with joblib.parallel_config(backend="loky", n_jobs=workers, inner_max_num_threads=1):
        if study in ("both", "ablation"):
            selection = pd.read_csv(TABLES_DIR / "clustering_k_selection.csv")
            k = selection[selection.selected].set_index("week").k.to_dict()
            groups = joblib.Parallel(verbose=5)(
                joblib.delayed(evaluate_stages)(week, name, k[week])
                for week in HORIZON_WEEKS for name in FAMILIES
            )
            save_rows(add_deltas(groups), "ablation_results.csv")
        if study in ("both", "lomo"):
            tasks = [(w, module) for w in HORIZON_WEEKS
                     for module in sorted(load_week(w).code_module.unique())]
            groups = joblib.Parallel(verbose=5)(
                joblib.delayed(evaluate_module)(week, module) for week, module in tasks
            )
            results = add_deltas(groups)
            save_rows(results, "lomo_results.csv")
            macro = results.groupby(["week", "model", "stage"], as_index=False)[
                ["pr_auc", "roc_auc", "brier", "recall_at_20", "delta_pr_auc", "delta_brier", "delta_recall_at_20"]
            ].mean()
            save_rows(macro, "lomo_macro.csv")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--study", choices=("both", "lomo", "ablation"), default="both")
    args = parser.parse_args()
    run(args.workers, args.study)
