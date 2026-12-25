"""Regression checks for OULAD eligibility, preprocessing and evaluation units."""
import unittest

import numpy as np
import pandas as pd

from src.ablation_lomo import lomo_partition
from src.data_audit import active_enrollments
from src.models import FAMILIES, columns_for, fit_predict
from src.train_eval import advisor_capacity
from src.unsupervised import BEHAVIOR_CLUSTER_FEATURES


def example():
    rng = np.random.default_rng(11)
    n = 120
    frame = pd.DataFrame({col: rng.uniform(1, 10, n) for col in BEHAVIOR_CLUSTER_FEATURES})
    frame["id_student"] = np.arange(n)
    frame["code_presentation"] = "2013B"
    frame["code_module"] = np.where(frame.index < 60, "AAA", "BBB")
    frame["gender"] = np.where(frame.index % 2, "M", "F")
    frame["date_registration"] = -1
    frame["date_unregistration"] = np.nan
    frame["at_risk"] = rng.integers(0, 2, n)
    frame["withdrawn_only"] = frame.at_risk
    frame["final_result"] = "Fail"
    frame.loc[::7, "assess_mean_score"] = np.nan
    frame["rel_clicks_pct"] = 0.5
    return frame


class TestPipeline(unittest.TestCase):
    def test_cutoff(self):
        df = pd.DataFrame({"date_registration": [27, 28, 29, np.nan, -1],
                           "date_unregistration": [28, 29, np.nan, np.nan, np.nan]})
        self.assertEqual(active_enrollments(df, 28).tolist(), [False, True, False, False, True])

    def test_stage_whitelist(self):
        df = example()
        stages = [set(columns_for(df, f"M{i}")) for i in range(1, 6)]
        self.assertTrue(stages[0] < stages[1] < stages[2] < stages[3])
        self.assertEqual(stages[3], stages[4])
        self.assertTrue(stages[3].isdisjoint(
            {"id_student", "code_module", "date_unregistration", "final_result", "at_risk", "withdrawn_only"}
        ))

    def test_module_purge(self):
        df = example()
        df.loc[60, "id_student"] = 0
        train, test, removed = lomo_partition(df, "BBB")
        self.assertEqual(removed, 1)
        self.assertFalse(set(train.id_student) & set(test.id_student))
        self.assertEqual(set(train.code_module), {"AAA"})
        self.assertAlmostEqual(train.rel_clicks_pct.max(), 1.0)

    def test_budget_per_person_per_term(self):
        frame = example().iloc[:10].copy()
        frame.loc[1, "id_student"] = 0
        frame["at_risk"] = 0
        frame.loc[1, "at_risk"] = 1
        result = advisor_capacity(frame, np.linspace(1, 0, 10))[1]
        self.assertEqual(result["students"], 9)
        self.assertEqual(result["flagged_count"], 1)
        self.assertEqual(result["recall_at_k"], 1)

    def test_missing_scores_and_new_category(self):
        train = example()
        test = train.iloc[:6].copy()
        test["gender"] = "Unknown"
        test["assess_mean_score"] = np.nan
        for name in FAMILIES:
            with self.subTest(name=name):
                _, p = fit_predict(name, train, test, "M5", k=3)
                self.assertEqual(len(p), len(test))
                self.assertTrue(np.isfinite(p).all())
