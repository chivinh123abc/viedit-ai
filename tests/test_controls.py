"""Controls for the extended OULAD analyses, using synthetic data only."""
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from src import fairness_study, models, sensitivity_calibration as sensitivity, tuning


class Controls(unittest.TestCase):
    def test_threshold_tie_and_test_labels(self):
        # At 0.9 and 0.1 F1 is 2/3. Keep the more selective cutoff.
        y, p = [1, 0, 0, 1], [.9, .7, .3, .1]
        self.assertEqual(sensitivity.choose_threshold(y, p)[0], .9)
        for labels in ([1, 0], [0, 1]):
            row = sensitivity.threshold_metrics(y, p, labels, np.array([.9, .8]))
            self.assertEqual(row["threshold_oof"], .9)
            self.assertEqual(row["flagged_at_t_star"], 1)
            self.assertEqual(row["flagged_at_05"], 2)

    def test_out_of_fold_student_isolation(self):
        data = pd.DataFrame(dict(id_student=np.repeat(range(10), 2), split="train_2013"))
        def predict(name, train, valid):
            self.assertTrue(set(train.id_student).isdisjoint(valid.id_student))
            return None, valid.id_student.to_numpy() / 10
        with patch.object(sensitivity, "fit_predict", side_effect=predict):
            np.testing.assert_allclose(sensitivity.grouped_oof(data), data.id_student / 10)
            data.loc[0, "split"] = "test_2014"
            with self.assertRaises(ValueError):
                sensitivity.grouped_oof(data)

    def test_group_size_changes_reporting_only(self):
        detail = pd.DataFrame(dict(group=["a", "b", "c"], n=[200, 200, 100],
                                   positives=[10, 20, 10], tpr_recall=[.5, .5, 0]))
        result = fairness_study.group_sensitivity(detail)
        self.assertEqual(result["tpr_gap_all"], .5)
        self.assertEqual(result["tpr_gap_min_n"], 0)
        self.assertAlmostEqual(result["weighted_tpr_sd"], .2)
        self.assertEqual(result["excluded_groups"], "c")
        self.assertTrue(np.isnan(fairness_study.group_sensitivity(detail, 201)["tpr_gap_min_n"]))

    def test_tuning_reference_and_folds(self):
        for name in tuning.SEARCH:
            grid = tuning.candidates(name)
            self.assertEqual(len({tuple(sorted(p.items())) for p in grid}), 6)
            default = models.estimator(name).get_params()
            for key, value in grid[0].items():
                self.assertEqual(default[key], value)
        folds = pd.DataFrame([dict(week=8, model="LR", fold=f, pr_auc=.7,
                                   candidate=i, params=str(i)) for i in [1, 0] for f in range(1, 6)])
        grid = tuning.select(folds)
        self.assertEqual(grid.loc[grid.selected, "candidate"].item(), 0)
        with self.assertRaises(ValueError):
            tuning.select(folds.iloc[1:])

    def test_mlp_early_stop_and_full_refit(self):
        groups = np.repeat(range(20), 2)
        X = pd.DataFrame({"numeric": groups})
        y = np.tile([0, 1], 20)
        model = models.make_model("MLP", X, groups)
        with patch.object(models, "average_precision_score", return_value=.5) as metric:
            models.fit_mlp(model, X, y, groups)
        self.assertEqual(metric.call_count, model[-1].n_iter_no_change + 1)
        self.assertEqual(model[-1].selected_epochs_, 1)
        self.assertEqual(model[-1].t_, len(y))
        self.assertTrue(np.isfinite(model.predict_proba(X)).all())
