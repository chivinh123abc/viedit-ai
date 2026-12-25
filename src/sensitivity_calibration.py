"""Out-of-fold calibration and controlled sensitivity tests for the selected M4."""
import numpy as np
import pandas as pd
from scipy.special import logit
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.metrics import precision_recall_curve, precision_score, recall_score, f1_score

from src.config import ARTIFACTS_DIR, HORIZON_WEEKS, KEY_COLS, RANDOM_SEED, TABLES_DIR
from src.data_audit import load_raw_tables
from src.features import _build_assessment_features, build_horizon_dataset
from src.models import columns_for, fit_predict
from src.train_eval import evaluate, save_rows, temporal_data

MODEL = "CatBoost"


def selected_data(week):
    train, test = temporal_data(week)
    main = pd.read_csv(TABLES_DIR / "main_temporal_results.csv")
    chosen = main[(main.week == week) & main.selected]
    if chosen.model.tolist() != [MODEL]:
        raise ValueError("The selected model changed. Review downstream studies.")
    pred = pd.read_parquet(ARTIFACTS_DIR / f"predictions_w{week:02d}_{MODEL}.parquet")
    keys = [*KEY_COLS, "at_risk"]
    pd.testing.assert_frame_equal(pred[keys], test[keys].reset_index(drop=True))
    scores = pred.probability.to_numpy()
    np.testing.assert_allclose(evaluate(test, scores)["pr_auc"], chosen.pr_auc.iloc[0])
    return train, test, scores


def grouped_oof(train):
    """Each probability uses only the four other student folds."""
    if not train.split.eq("train_2013").all():
        raise ValueError("Only 2013 observations may determine thresholds or calibrators")
    oof = np.full(len(train), np.nan)
    for left, right in GroupKFold(5).split(train, groups=train.id_student):
        _, oof[right] = fit_predict(MODEL, train.iloc[left], train.iloc[right])
    if not np.isfinite(oof).all():
        raise ValueError("Incomplete OOF predictions")
    return oof


def choose_threshold(y, oof):
    """Exact empirical F1 maximum at a distinct OOF score. Highest threshold wins ties."""
    precision, recall, levels = precision_recall_curve(y, oof)
    denom = precision[:-1] + recall[:-1]
    f1 = np.divide(2 * precision[:-1] * recall[:-1], denom, out=np.zeros_like(levels), where=denom > 0)
    i = np.flatnonzero(np.isclose(f1, f1.max(), atol=1e-12, rtol=0))[-1]
    return float(levels[i]), float(f1[i])


def threshold_metrics(train_y, oof, test_y, scores):
    cutoff, oof_f1 = choose_threshold(train_y, oof)
    pred = scores >= cutoff
    return dict(threshold_oof=cutoff, f1_oof=oof_f1, f1_at_t_star=f1_score(test_y, pred),
                precision_at_t_star=precision_score(test_y, pred, zero_division=0),
                recall_at_t_star=recall_score(test_y, pred, zero_division=0),
                flagged_at_t_star=int(pred.sum()), flagged_at_05=int((scores >= .5).sum()))


def calibrate(train, scores, oof=None):
    """Learn two mappings from grouped out-of-fold predictions, without test labels."""
    if oof is None:
        oof = grouped_oof(train)
    y = train.at_risk.to_numpy()
    def margin(p):
        return logit(np.clip(p, 1e-12, 1 - 1e-12)).reshape(-1, 1)
    # Use the unpenalized fit on both old and new scikit-learn APIs.
    penalty = {"alpha": 0.0} if "alpha" in LogisticRegression().get_params() else {"C": np.inf}
    sigmoid = LogisticRegression(**penalty, tol=1e-9).fit(margin(oof), y)
    isotonic = IsotonicRegression(out_of_bounds="clip").fit(oof, y)
    return {"Raw": scores, "Platt": sigmoid.predict_proba(margin(scores))[:, 1],
            "Isotonic": isotonic.predict(scores)}


def reliability(y, scores):
    # Same boundaries as expected_calibration_error, including p=1 in the last bin.
    bucket = np.searchsorted(np.linspace(0, 1, 11)[1:-1], scores, side="right")
    frame = pd.DataFrame(dict(bin=bucket, predicted=scores, observed=np.asarray(y)))
    return frame.groupby("bin", as_index=False).agg(
        n=("observed", "size"), predicted=("predicted", "mean"), observed=("observed", "mean")
    )


def delayed_submissions(tables, cutoff, days=7):
    """Mask scores only. Keep submission dates, deadlines and receipt indicators."""
    submissions = tables["studentAssessment"].copy()
    meta = tables["assessments"].set_index("id_assessment").loc[submissions.id_assessment]
    due = meta.date.to_numpy()
    received = submissions.date_submitted.to_numpy()
    available = np.maximum(due, received)
    pending = (meta.assessment_type.to_numpy() == "TMA") & (available + days > cutoff)
    submissions.loc[pending, "score"] = np.nan
    return submissions


def delayed_data(frame, tables, submissions, cutoff):
    keys = frame[list(KEY_COLS)].reset_index(drop=True)
    feats = _build_assessment_features(keys, tables["assessments"], submissions, cutoff)
    pd.testing.assert_frame_equal(feats[list(KEY_COLS)], keys)
    cols = feats.filter(regex="^assess_").columns
    out = frame.copy()
    for col in cols:
        out[col] = feats[col].to_numpy()
    # The only assessment peer feature uses receipt rate, which stays unchanged.
    pd.testing.assert_series_equal(out.assess_submission_rate, frame.assess_submission_rate)
    changed = (frame[cols].ne(out[cols]) & ~(frame[cols].isna() & out[cols].isna())).any(axis=1)
    return out, int(changed.sum())


def unfiltered(tables, week):
    """Explicitly opt in to the invalid population for this negative control only."""
    registration = tables["studentRegistration"]
    shadow = dict(tables, studentRegistration=registration.assign(date_unregistration=np.nan))
    frame = build_horizon_dataset(shadow, week).drop(columns="date_unregistration")
    frame = frame.merge(registration[[*KEY_COLS, "date_unregistration"]],
                        on=list(KEY_COLS), validate="one_to_one")
    if "date_unregistration" in columns_for(frame, "M4"):
        raise ValueError("Withdrawal dates cannot be covariates")
    frame = frame.sample(frac=1, random_state=RANDOM_SEED)
    return frame[frame.split == "train_2013"], frame[frame.split == "test_2014"]


def run():
    tables = load_raw_tables()
    comparison, bins, sensitivity = [], [], []
    for week in HORIZON_WEEKS:
        train, test, raw = selected_data(week)
        cutoff = week * 7
        info = dict(week=week, model=MODEL)
        active_oof = grouped_oof(train)
        for method, prob in calibrate(train, raw, active_oof).items():
            measures = evaluate(test, prob)
            curve = reliability(test.at_risk, prob)
            np.testing.assert_allclose(np.average(abs(curve.predicted - curve.observed),
                                                  weights=curve.n), measures["ece"])
            comparison.append(dict(**info, method=method, n_train=len(train), **measures))
            bins.append(curve.assign(**info, method=method))

        def record(scenario, left, right, prob, changed_train=0, changed_test=0, oof=None):
            extra = {} if oof is None else threshold_metrics(left.at_risk, oof, right.at_risk, prob)
            sensitivity.append(dict(**extra,
                **info, scenario=scenario, n_train=len(left),
                train_prior=int(left.date_unregistration.le(cutoff).sum()),
                test_prior=int(right.date_unregistration.le(cutoff).sum()),
                changed_train=changed_train, changed_test=changed_test,
                target="withdrawn_only" if scenario == "withdrawn_only" else "at_risk",
                **evaluate(right, prob)
            ))

        record("active", train, test, raw, oof=active_oof)
        left = train.assign(at_risk=train.withdrawn_only)
        right = test.assign(at_risk=test.withdrawn_only)
        withdraw_oof = grouped_oof(left)
        record("withdrawn_only", left, right, fit_predict(MODEL, left, right)[1], oof=withdraw_oof)
        submissions = delayed_submissions(tables, cutoff)
        left, n_train = delayed_data(train, tables, submissions, cutoff)
        right, n_test = delayed_data(test, tables, submissions, cutoff)
        record("tma_7d", left, right, fit_predict(MODEL, left, right)[1], n_train, n_test)

        left, right = unfiltered(tables, week)
        for enlarged, active in ((left, train), (right, test)):
            subset = enlarged.loc[~enlarged.date_unregistration.le(cutoff)]
            pd.testing.assert_index_equal(subset.set_index(list(KEY_COLS)).index.sort_values(),
                                          active.set_index(list(KEY_COLS)).index.sort_values())
        _, prob = fit_predict(MODEL, left, right)
        record("unfiltered", left, right, prob)
        keep = ~right.date_unregistration.le(cutoff)
        record("unfiltered_on_active", left, right.loc[keep], prob[keep])
        print(f"Week {week} finished, {n_test} delayed, {(~keep).sum()} prior withdrawals")
    save_rows(comparison, "calibration_comparison.csv")
    save_rows(pd.concat(bins), "calibration_bins.csv")
    save_rows(sensitivity, "sensitivity_withdrawn_and_leakage.csv")


if __name__ == "__main__":
    run()
