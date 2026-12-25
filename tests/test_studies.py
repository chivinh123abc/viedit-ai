"""Synthetic regression tests for study boundaries, fairness and calibration."""
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from src.fairness_study import allocate, frontier, imd_group, people
from src.metrics import expected_calibration_error
from src.sensitivity_calibration import calibrate, delayed_submissions, reliability


class StudyTests(unittest.TestCase):
    def test_pending_scores_only(self):
        tasks = pd.DataFrame({"id_assessment": [1, 2, 3, 4], "date": [21, 22, 18, 27],
                              "assessment_type": ["TMA", "TMA", "TMA", "CMA"]})
        records = pd.DataFrame({"id_assessment": [1, 2, 3, 4], "date_submitted": [20, 18, 22, 27],
                                "score": [70., 80., 90., 100.]})
        delayed = delayed_submissions({"assessments": tasks, "studentAssessment": records}, 28)
        np.testing.assert_allclose(delayed.score, [70., np.nan, np.nan, 100.])
        pd.testing.assert_series_equal(records.date_submitted, delayed.date_submitted)
        self.assertFalse(records.score.isna().any())

    def test_group_calibration(self):
        frame = pd.DataFrame({"id_student": np.repeat(range(20), 2), "at_risk": [0, 1] * 20, "split": "train_2013"})
        seen = []
        def predict(name, train, held):
            self.assertFalse(set(train.id_student) & set(held.id_student))
            seen.extend(held.index)
            return None, np.tile([.3, .7], len(held) // 2)
        with patch("src.sensitivity_calibration.fit_predict", side_effect=predict):
            results = calibrate(frame, np.array([0., .3, .7, 1.]))
        self.assertEqual(sorted(seen), list(frame.index))
        for probs in results.values():
            self.assertTrue(((probs >= 0) & (probs <= 1)).all())

    def test_reliability_boundaries(self):
        p, y = np.linspace(0, 1, 11), np.array([0, 1] * 5 + [1])
        bins = reliability(y, p)
        self.assertEqual(bins.n.sum(), len(y))
        self.assertAlmostEqual(np.average(abs(bins.predicted - bins.observed), weights=bins.n),
                               expected_calibration_error(y, p))

    def test_unique_within_term(self):
        df = pd.DataFrame(dict(id_student=[4, 4, 4], code_presentation=["B", "B", "J"],
                               at_risk=[1, 0, 0], imd_band="10-20", highest_education="A",
                               age_band="A", gender="F", disability="N"), index=[19, 23, 1])
        result = people(df, [.3, .8, .2])
        self.assertEqual(result.position.tolist(), [1, 2])
        self.assertEqual(result.at_risk.tolist(), [1, 0])
        self.assertEqual([imd_group(x) for x in ["10-20", "30-40%", "70-80%", None]],
                         ["0-30%", "30-70%", "70-100%", "Missing"])

    def test_budget_and_frontier(self):
        terms = np.repeat(["B", "J"], [17, 23])
        scores = np.arange(40) / 40
        groups = np.tile(["A", "B"], 20)
        for alpha in (0, .25, .5, .75, 1):
            flags = allocate(scores, terms, groups, .2, alpha, {"A": .15, "B": .49})
            self.assertEqual((flags[:17].sum(), flags[17:].sum()), (3, 4))
        points = pd.DataFrame({"equal_opportunity_diff": [.1, .1, .2, .05],
                               "overall_recall": [.7, .6, .8, .5]})
        self.assertEqual(frontier(points), [True, False, True, True])
