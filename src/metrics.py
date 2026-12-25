"""Evaluation, calibration, capacity-constrained, and fairness metrics."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    matthews_corrcoef,
    roc_auc_score,
)

from src.config import CAPACITY_BUDGETS, RANDOM_SEED


def expected_calibration_error(
    y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 10
) -> float:
    """Compute Expected Calibration Error (ECE) using uniform probability bins."""
    y_true = np.asarray(y_true, dtype=float)
    y_prob = np.clip(np.asarray(y_prob, dtype=float), 0.0, 1.0)
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y_true)
    if n == 0:
        return 0.0
    for i in range(n_bins):
        low, high = bins[i], bins[i + 1]
        if i == n_bins - 1:
            mask = (y_prob >= low) & (y_prob <= high)
        else:
            mask = (y_prob >= low) & (y_prob < high)
        count = int(mask.sum())
        if count > 0:
            avg_conf = float(y_prob[mask].mean())
            avg_acc = float(y_true[mask].mean())
            ece += (count / n) * abs(avg_acc - avg_conf)
    return float(ece)


def top_k_flags(y_prob: np.ndarray, capacity_frac: float) -> np.ndarray:
    """Flag exactly floor(capacity_frac * n) highest-risk students (deterministic tie-break)."""
    y_prob = np.asarray(y_prob, dtype=float)
    n = len(y_prob)
    k = max(1, min(n, int(np.floor(capacity_frac * n))))
    order = np.argsort(-y_prob, kind="mergesort")
    flags = np.zeros(n, dtype=int)
    flags[order[:k]] = 1
    return flags


def capacity_metrics(
    y_true: np.ndarray, y_prob: np.ndarray, capacity_frac: float
) -> dict[str, float]:
    """Compute Recall@K, Precision@K, and Lift@K at a given advisor capacity fraction."""
    y_true = np.asarray(y_true, dtype=int)
    flags = top_k_flags(y_prob, capacity_frac)
    flagged = int(flags.sum())
    positives = int(y_true.sum())
    tp = int(((flags == 1) & (y_true == 1)).sum())
    precision = tp / flagged if flagged > 0 else 0.0
    recall = tp / positives if positives > 0 else 0.0
    base_rate = positives / len(y_true) if len(y_true) > 0 else 0.0
    lift = precision / base_rate if base_rate > 0 else 0.0
    return {
        "capacity_frac": capacity_frac,
        "flagged_count": float(flagged),
        "precision_at_k": float(precision),
        "recall_at_k": float(recall),
        "lift_at_k": float(lift),
    }


def evaluate_predictions(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    threshold: float = 0.5,
    capacities: tuple[float, ...] = CAPACITY_BUDGETS,
) -> dict[str, float]:
    """Compute full suite of discrimination, calibration, and capacity-constrained metrics."""
    y_true = np.asarray(y_true, dtype=int)
    y_prob = np.clip(np.asarray(y_prob, dtype=float), 0.0, 1.0)
    y_pred = (y_prob >= threshold).astype(int)
    tn, fp, fn, tp = map(int, confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel())
    recall = tp / max(1, tp + fn)
    specificity = tn / max(1, tn + fp)

    metrics: dict[str, float] = {
        "n_samples": float(len(y_true)),
        "pos_rate": float(y_true.mean()),
        "pr_auc": float(average_precision_score(y_true, y_prob)),
        "roc_auc": float(roc_auc_score(y_true, y_prob)),
        "threshold": threshold,
        "accuracy": (tp + tn) / len(y_true),
        "balanced_accuracy": (recall + specificity) / 2,
        "precision": tp / max(1, tp + fp),
        "recall": recall,
        "specificity": specificity,
        "npv": tn / max(1, tn + fn),
        "f1": float(f1_score(y_true, y_pred, zero_division=0)),
        "mcc": float(matthews_corrcoef(y_true, y_pred)),
        "tp": tp, "fp": fp, "tn": tn, "fn": fn,
        "brier": float(brier_score_loss(y_true, y_prob)),
        "ece": float(expected_calibration_error(y_true, y_prob, n_bins=10)),
    }
    for cap in capacities:
        cm = capacity_metrics(y_true, y_prob, cap)
        pct = int(round(cap * 100))
        metrics[f"recall_at_{pct}"] = cm["recall_at_k"]
        metrics[f"precision_at_{pct}"] = cm["precision_at_k"]
        metrics[f"lift_at_{pct}"] = cm["lift_at_k"]
    return metrics


def bootstrap_ci(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    n_boot: int = 300,
    seed: int = RANDOM_SEED,
    groups: np.ndarray | None = None,
) -> dict[str, tuple[float, float]]:
    """Resample whole students when a student contributes multiple enrollments."""
    rng = np.random.default_rng(seed)
    y_true = np.asarray(y_true, dtype=int)
    y_prob = np.asarray(y_prob, dtype=float)
    n = len(y_true)

    if groups is not None:
        if len(groups) != n:
            raise ValueError("Group count must match the observations")
        _, inverse = np.unique(np.asarray(groups), return_inverse=True)
        n_groups = inverse.max() + 1

    pr_vals, roc_vals, rec20_vals = [], [], []
    for _ in range(n_boot):
        if groups is None:
            idx = rng.integers(0, n, size=n)
        else:
            sampled = rng.integers(0, n_groups, size=n_groups)
            multiplicity = np.bincount(sampled, minlength=n_groups)
            idx = np.repeat(np.arange(n), multiplicity[inverse])
        yt = y_true[idx]
        if yt.min() == yt.max():
            continue
        yp = y_prob[idx]
        pr_vals.append(average_precision_score(yt, yp))
        roc_vals.append(roc_auc_score(yt, yp))
        rec20_vals.append(capacity_metrics(yt, yp, 0.20)["recall_at_k"])

    def _ci(vals: list[float]) -> tuple[float, float]:
        arr = np.asarray(vals, dtype=float)
        return (float(np.percentile(arr, 2.5)), float(np.percentile(arr, 97.5)))

    return {
        "pr_auc_ci95": _ci(pr_vals),
        "roc_auc_ci95": _ci(roc_vals),
        "recall_at_20_ci95": _ci(rec20_vals),
    }


def group_fairness_audit(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    y_flag: np.ndarray,
    groups: pd.Series | np.ndarray,
    min_group_size: int = 30,
) -> tuple[pd.DataFrame, dict[str, float]]:
    """Compute per-group performance and fairness disparity gaps."""
    df = pd.DataFrame(
        {
            "y_true": np.asarray(y_true, dtype=int),
            "y_prob": np.clip(np.asarray(y_prob, dtype=float), 0.0, 1.0),
            "y_flag": np.asarray(y_flag, dtype=int),
            "group": pd.Series(groups).astype(str).to_numpy(),
        }
    )

    rows = []
    for grp, sub in df.groupby("group", sort=True):
        if len(sub) < min_group_size:
            continue
        pos = int((sub["y_true"] == 1).sum())
        neg = int((sub["y_true"] == 0).sum())
        tp = int(((sub["y_flag"] == 1) & (sub["y_true"] == 1)).sum())
        fp = int(((sub["y_flag"] == 1) & (sub["y_true"] == 0)).sum())
        flagged = int((sub["y_flag"] == 1).sum())
        rows.append(
            {
                "group": grp,
                "n": int(len(sub)),
                "base_at_risk_rate": float(sub["y_true"].mean()),
                "selection_rate": float(sub["y_flag"].mean()),
                "tpr_recall": tp / pos if pos > 0 else np.nan,
                "fpr": fp / neg if neg > 0 else np.nan,
                "precision": tp / flagged if flagged > 0 else np.nan,
                "mean_pred_prob": float(sub["y_prob"].mean()),
                "brier": float(brier_score_loss(sub["y_true"], sub["y_prob"])),
                "pr_auc": float(average_precision_score(sub["y_true"], sub["y_prob"]))
                if 0 < pos < len(sub)
                else np.nan,
            }
        )

    per_group = pd.DataFrame(rows)
    if per_group.empty:
        return per_group, {}

    summary = {
        "n_groups_audited": float(len(per_group)),
        "demographic_parity_diff": float(
            per_group["selection_rate"].max() - per_group["selection_rate"].min()
        ),
        "equal_opportunity_diff": float(
            per_group["tpr_recall"].max() - per_group["tpr_recall"].min()
        ),
        "fpr_diff": float(per_group["fpr"].max() - per_group["fpr"].min()),
        "brier_diff": float(per_group["brier"].max() - per_group["brier"].min()),
        "overall_recall": float(
            ((df["y_flag"] == 1) & (df["y_true"] == 1)).sum() / max(int(df["y_true"].sum()), 1)
        ),
        "overall_precision": float(
            ((df["y_flag"] == 1) & (df["y_true"] == 1)).sum() / max(int(df["y_flag"].sum()), 1)
        ),
    }
    return per_group, summary


def fairness_aware_capacity_flags(
    y_prob: np.ndarray,
    groups: pd.Series | np.ndarray,
    capacity_frac: float,
    alpha: float = 0.5,
    mode: str = "demographic_parity",
    group_base_rates: dict[str, float] | None = None,
) -> np.ndarray:
    """Allocate exactly floor(capacity_frac * n) advisor slots with fairness blending.

    Parameters
    ----------
    y_prob : array of predicted risk probabilities.
    groups : sensitive group label per student.
    capacity_frac : total advisor intervention capacity fraction in (0, 1).
    alpha : fairness strength in [0, 1].
        - alpha = 0.0 reproduces unconstrained global Top-K ranking.
        - alpha = 1.0 allocates slots strictly according to the fairness target:
          * mode='demographic_parity': proportional to group size (equal selection rate).
          * mode='equal_opportunity': proportional to estimated positive count per group
            using training-set group_base_rates (equalized expected recall across groups).
    """
    y_prob = np.asarray(y_prob, dtype=float)
    grp_arr = pd.Series(groups).astype(str).to_numpy()
    n = len(y_prob)
    total_budget = max(1, min(n, int(np.floor(capacity_frac * n))))

    if alpha <= 0.0:
        return top_k_flags(y_prob, capacity_frac)

    unconstrained = top_k_flags(y_prob, capacity_frac)
    unique_groups = sorted(set(grp_arr.tolist()))

    # Compute unconstrained counts and target fair quotas per group.
    unc_counts: dict[str, float] = {}
    fair_weights: dict[str, float] = {}
    group_indices: dict[str, np.ndarray] = {}

    for g in unique_groups:
        idx = np.where(grp_arr == g)[0]
        group_indices[g] = idx
        unc_counts[g] = float(unconstrained[idx].sum())
        if mode == "equal_opportunity" and group_base_rates is not None:
            rate = float(group_base_rates.get(g, np.mean(list(group_base_rates.values()))))
            fair_weights[g] = max(len(idx) * rate, 1e-6)
        else:
            fair_weights[g] = float(len(idx))

    total_w = sum(fair_weights.values())
    raw_quotas: dict[str, float] = {}
    for g in unique_groups:
        fair_q = total_budget * (fair_weights[g] / total_w)
        blended = (1.0 - alpha) * unc_counts[g] + alpha * fair_q
        raw_quotas[g] = min(float(len(group_indices[g])), max(0.0, blended))

    # Largest-remainder integer rounding respecting exact total_budget and group sizes.
    int_quotas = {g: int(np.floor(raw_quotas[g])) for g in unique_groups}
    remainder = total_budget - sum(int_quotas.values())
    if remainder > 0:
        order_g = sorted(
            unique_groups,
            key=lambda g: (raw_quotas[g] - int_quotas[g]),
            reverse=True,
        )
        for g in order_g:
            if remainder == 0:
                break
            if int_quotas[g] < len(group_indices[g]):
                int_quotas[g] += 1
                remainder -= 1
    elif remainder < 0:
        order_g = sorted(
            unique_groups,
            key=lambda g: (raw_quotas[g] - int_quotas[g]),
        )
        for g in order_g:
            if remainder == 0:
                break
            if int_quotas[g] > 0:
                int_quotas[g] -= 1
                remainder += 1

    # Select top-q highest-risk students inside each group.
    flags = np.zeros(n, dtype=int)
    for g, q in int_quotas.items():
        if q <= 0:
            continue
        idx = group_indices[g]
        local_order = np.argsort(-y_prob[idx], kind="mergesort")
        flags[idx[local_order[:q]]] = 1
    return flags
