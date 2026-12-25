"""Exact CatBoost TreeSHAP on held-out enrollments and errors at a 20% term budget."""
import joblib
import numpy as np
import pandas as pd
from catboost import Pool
from scipy.special import expit

from src.config import ARTIFACTS_DIR
from src.fairness_study import allocate, people
from src.models import columns_for
from src.sensitivity_calibration import MODEL, selected_data
from src.train_eval import save_rows


def contributions(week, test, probability, pipeline=None):
    if pipeline is None:
        pipeline = joblib.load(ARTIFACTS_DIR / f"model_week{week:02d}.joblib")
    prep = pipeline.named_steps["preprocess"]
    matrix = prep.transform(test[columns_for(test, "M4")])
    values = pipeline.named_steps["model"].get_feature_importance(
        Pool(matrix), type="ShapValues", thread_count=2)
    # Combine signed contributions of all indicators of the same original field.
    names = list(prep.transformers_[0][2])
    _, encoder, columns = prep.transformers_[1]
    for name, categories in zip(columns, encoder.categories_):
        names.extend([name] * len(categories))
    effects = pd.DataFrame(values[:, :-1], columns=names).T.groupby(level=0).sum().T
    baseline = values[:, -1]
    reconstructed = expit(baseline + effects.sum(axis=1).to_numpy())
    error = abs(reconstructed - probability)
    np.testing.assert_allclose(reconstructed, probability, atol=1e-9, rtol=0)
    print(f"Week {week}, {len(test)} scores. Maximum reconstruction error {error.max():.2e}")
    return effects, baseline


def summarize(week, test, p, effects, baseline):
    persons = people(test, p)
    pos = persons.position.to_numpy()
    np.testing.assert_allclose(p[pos], persons.score)
    flags = allocate(persons.score, persons.code_presentation, None, .20)
    positive = persons.at_risk.to_numpy() == 1
    decisions = np.where(flags, np.where(positive, "TP", "FP"), np.where(positive, "FN", "TN"))
    observed = test.iloc[pos].reset_index(drop=True)
    summaries, cases = [], []
    for label in ("FN", "FP", "TP", "TN"):
        idx = np.flatnonzero(decisions == label)
        subset = observed.iloc[idx]
        summaries.append(dict(
            week=week, model=MODEL, budget=.2, outcome=label, n=len(idx),
            mean_risk=persons.score.iloc[idx].mean(), mean_days=subset.vle_active_days.mean(),
            median_recent_clicks=subset.vle_clicks_last14.median(),
            no_recent_click_rate=subset.vle_clicks_last14.eq(0).mean(),
            mean_submission_rate=subset.assess_submission_rate.mean(),
            mean_missed_due=subset.assess_n_missed_due.mean(),
            score_coverage=subset.assess_mean_score.notna().mean(),
            mean_score_if_known=subset.assess_mean_score.mean(),
        ))
        if label not in ("FN", "FP"):
            continue
        # Choose the closest to the group median among single-enrollment people.
        single = ~test.duplicated(["code_presentation", "id_student"], keep=False).to_numpy()[pos]
        scores = persons.score.iloc[idx]
        candidates = scores[single[idx]]
        person = (candidates - scores.median()).abs().idxmin()
        i = pos[person]
        terms = persons.code_presentation.eq(persons.code_presentation.iloc[person])
        threshold = persons.score[terms & (flags == 1)].min()
        row = dict(case=f"W{week:02d}-{label}", week=week, outcome=label, budget=.20,
                   score=p[i], term_cutoff=threshold, base_logit=baseline[i])
        # Show both sides of the decision, including protective signals in missed cases.
        signed = effects.iloc[i]
        top = signed.nlargest(2).index.append(signed.nsmallest(2).index)
        for j, feature in enumerate(top, 1):
            row[f"feature_{j}"] = feature
            row[f"value_{j}"] = test[feature].iloc[i]
            row[f"shap_{j}"] = effects[feature].iloc[i]
        row["other_logit"] = effects.iloc[i].drop(top).sum()
        cases.append(row)
    return summaries, cases


def run():
    features, errors, cases = [], [], []
    for week in (4, 12):
        _, test, scores = selected_data(week)
        effects, baseline = contributions(week, test, scores)
        means = effects.abs().mean().sort_values(ascending=False)
        features.append(pd.DataFrame(dict(
            week=week, model=MODEL, feature=means.index, mean_abs_shap=means.values,
            rank=np.arange(1, len(means) + 1), n=len(test),
        )))
        summary, examples = summarize(week, test, scores, effects, baseline)
        errors.extend(summary)
        cases.extend(examples)
    save_rows(pd.concat(features), "shap_top_features_w04_w12.csv")
    save_rows(errors, "error_analysis_summary.csv")
    save_rows(cases, "case_studies_shap.csv")


if __name__ == "__main__":
    run()
