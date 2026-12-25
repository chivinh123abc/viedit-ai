"""Audit fixed student budgets per presentation. Quotas never see 2014 outcomes."""
import numpy as np
import pandas as pd

from src.config import HORIZON_WEEKS, TABLES_DIR
from src.metrics import (expected_calibration_error, fairness_aware_capacity_flags,
                         group_fairness_audit, top_k_flags)
from src.sensitivity_calibration import MODEL, selected_data
from src.train_eval import save_rows

ATTRS = ("imd_band", "highest_education", "age_band", "gender", "disability")
ALPHAS = (0., .25, .5, .75, 1.)
PERSON = ["code_presentation", "id_student"]


def imd_group(value):
    if pd.isna(value) or value == "Missing":
        return "Missing"
    low = int(value.split("-")[0])
    return "0-30%" if low < 30 else "30-70%" if low < 70 else "70-100%"


def people(frame, probabilities=None):
    """One person per term, any adverse outcome and maximum score. Retain stable tie order."""
    by = frame.groupby(PERSON, sort=False)
    if by[list(ATTRS)].nunique(dropna=False).gt(1).any().any():
        raise ValueError("Inconsistent attributes for a person within a presentation")
    out = by[list(ATTRS)].first()
    out["imd_band"] = out.imd_band.map(imd_group)
    out["at_risk"] = by.at_risk.max()
    if probabilities is not None:
        tmp = frame[PERSON].assign(score=np.asarray(probabilities), position=np.arange(len(frame)))
        out["score"] = tmp.groupby(PERSON, sort=False).score.max()
        out["position"] = tmp.drop_duplicates(PERSON + ["score"]).sort_values(
            "score", ascending=False, kind="stable").drop_duplicates(PERSON).set_index(PERSON).position
    return out.reset_index()


def allocate(scores, terms, groups, budget, alpha=0., rates=None, mode="equal_opportunity"):
    flags = np.zeros(len(scores), dtype=int)
    for term in pd.unique(terms):
        idx = np.flatnonzero(np.asarray(terms) == term)
        local = np.asarray(scores)[idx]
        if alpha == 0:
            decisions = top_k_flags(local, budget)
        else:
            if mode == "equal_opportunity" and not rates:
                raise ValueError("Training prevalence required")
            decisions = fairness_aware_capacity_flags(
                local, np.asarray(groups)[idx], budget, alpha, mode, rates)
        if decisions.sum() != int(len(idx) * budget):
            raise ValueError(f"Wrong number of slots in {term}")
        flags[idx] = decisions
    return flags


def frontier(df, gap_col="equal_opportunity_diff"):
    """Mark nondominated points for a particular horizon, budget and attribute."""
    gap, recall = df[gap_col].to_numpy(), df.overall_recall.to_numpy()
    return [not np.any((gap <= g) & (recall >= r) & ((gap < g) | (recall > r)))
            for g, r in zip(gap, recall)]


def audit(test, rates, budget, alpha, attr, mode):
    flags = allocate(test.score, test.code_presentation, test[attr], budget, alpha, rates, mode)
    detail, summary = group_fairness_audit(test.at_risk, test.score, flags, test[attr], min_group_size=1)
    by = test.assign(flag=flags).groupby(attr)
    detail["train_base_rate"] = detail.group.map(rates)
    detail["positives"] = detail.group.map(by.at_risk.sum())
    detail["flagged"] = detail.group.map(by.flag.sum())
    detail["ece"] = detail.group.map({g: expected_calibration_error(d.at_risk, d.score)
                                     for g, d in by})
    summary.update(ece_diff=detail.ece.max() - detail.ece.min(), n=len(test),
                   flagged=int(flags.sum()), min_positives=int(detail.positives.min()))
    return detail, summary


def group_sensitivity(detail, min_n=200):
    """Measure sensitivity after allocation. Never remove people from the assignment."""
    eligible = detail.loc[detail.positives.gt(0)]
    keep = eligible[eligible.n >= min_n]
    recalls = eligible.tpr_recall
    mean = np.average(recalls, weights=eligible.n)
    return {
        "tpr_gap_all": recalls.max() - recalls.min(),
        "tpr_gap_min_n": keep.tpr_recall.max() - keep.tpr_recall.min() if len(keep) >= 2 else np.nan,
        "weighted_tpr_sd": np.sqrt(np.average((recalls - mean)**2, weights=eligible.n)),
        "min_n": min_n, "n_groups": len(eligible), "n_groups_kept": len(keep),
        "excluded_groups": " | ".join(sorted(eligible.loc[eligible.n < min_n, "group"])),
        "n_excluded": int(eligible.loc[eligible.n < min_n, "n"].sum()),
        "highest_recall": eligible.loc[recalls.idxmax(), "group"],
        "lowest_recall": eligible.loc[recalls.idxmin(), "group"],
    }


def run(mode="equal_opportunity"):
    if mode not in ("equal_opportunity", "demographic_parity"):
        raise ValueError(mode)
    gap_col = mode + "_diff"
    details, curves, capacity, sensitivity = [], [], [], []
    previous = pd.read_csv(TABLES_DIR / "advisor_capacity_by_term.csv")
    for week in HORIZON_WEEKS:
        train, raw, p = selected_data(week)
        test = people(raw, p)
        ref = people(train)
        for pct in range(5, 41, 5):
            budget = pct / 100
            flags = allocate(test.score, test.code_presentation, None, budget)
            tp = int(test.at_risk[flags == 1].sum())
            capacity.append(dict(week=week, model=MODEL, budget=budget, n=len(test),
                                 flagged=int(flags.sum()), recall=tp / test.at_risk.sum(),
                                 precision=tp / flags.sum(), prevalence=test.at_risk.mean(),
                                 random_recall=flags.mean()))
            if pct not in (15, 20):
                continue
            for term, group in test.assign(flag=flags).groupby("code_presentation"):
                old = previous[(previous.week == week) & (previous.model == MODEL)
                               & (previous.term == term) & (previous.capacity_frac == budget)].iloc[0]
                hits = group.at_risk[group.flag == 1].sum()
                np.testing.assert_allclose([group.flag.sum(), hits / group.at_risk.sum()],
                                           [old.flagged_count, old.recall_at_k])
            for attr in ATTRS:
                rates = ref.groupby(attr).at_risk.mean().to_dict()
                rows = []
                for alpha in ALPHAS:
                    detail, summary = audit(test, rates, budget, alpha, attr, mode)
                    info = dict(week=week, model=MODEL, budget=budget, attribute=attr, alpha=alpha)
                    detail["train_n"] = detail.group.map(ref.groupby(attr).size())
                    detail["train_positives"] = detail.group.map(ref.groupby(attr).at_risk.sum())
                    detail["base_rate_shift"] = detail.base_at_risk_rate - detail.train_base_rate
                    detail["true_positives"] = (detail.tpr_recall * detail.positives).round().astype("Int64")
                    sensitivity.append(dict(**info, **group_sensitivity(detail)))
                    details.append(detail.assign(**info))
                    rows.append(dict(**info, **summary))
                block = pd.DataFrame(rows)
                curves.append(block.assign(pareto=frontier(block, gap_col)))
        print(f"Week {week}: {len(test)} student-terms")
    suffix = "_dp" if mode == "demographic_parity" else ""
    save_rows(sensitivity, f"fairness_group_sensitivity{suffix}.csv")
    save_rows(pd.concat(details), f"fairness_audit_detail{suffix}.csv")
    save_rows(pd.concat(curves), f"fairness_pareto_curve{suffix}.csv")
    if not suffix:
        save_rows(capacity, "capacity_curves.csv")


if __name__ == "__main__":
    run()
    run("demographic_parity")
