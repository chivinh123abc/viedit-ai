"""Unit tests for evaluation metrics, calibration, and fairness-aware capacity allocation."""

from __future__ import annotations

import unittest

import numpy as np

from src.metrics import (
    capacity_metrics,
    expected_calibration_error,
    fairness_aware_capacity_flags,
    group_fairness_audit,
    top_k_flags,
)


class TestMetricsAndFairness(unittest.TestCase):
    def test_top_k_and_capacity_metrics(self) -> None:
        y_true = np.array([1, 1, 0, 1, 0, 0, 0, 0, 0, 0])
        y_prob = np.array([0.95, 0.85, 0.70, 0.60, 0.40, 0.30, 0.20, 0.10, 0.05, 0.01])

        flags = top_k_flags(y_prob, 0.20)
        self.assertEqual(int(flags.sum()), 2)
        cm = capacity_metrics(y_true, y_prob, 0.20)
        self.assertAlmostEqual(cm["precision_at_k"], 1.0)
        self.assertAlmostEqual(cm["recall_at_k"], 2.0 / 3.0)

    def test_threshold_counts_are_not_top_k(self):
        from src.metrics import evaluate_predictions
        m = evaluate_predictions([1, 1, 1, 0, 0, 0], [.8, .5, .1, .7, .1, .2])
        self.assertEqual([m[k] for k in ("tp", "fp", "tn", "fn")], [2, 1, 2, 1])
        for k in ("accuracy", "balanced_accuracy", "precision", "recall", "specificity", "npv", "f1"):
            self.assertAlmostEqual(m[k], 2/3)
        self.assertAlmostEqual(m["mcc"], 1/3)
        self.assertAlmostEqual(m["recall_at_20"], 1/3)

    def test_ece_zero_for_perfect_calibration(self) -> None:
        y_true = np.array([0, 0, 1, 1])
        y_prob = np.array([0.0, 0.0, 1.0, 1.0])
        self.assertAlmostEqual(expected_calibration_error(y_true, y_prob), 0.0)

    def test_fairness_aware_capacity_respects_exact_budget_and_reduces_gap(self) -> None:
        # Group A has higher scores than Group B, causing demographic parity gap at alpha=0.
        rng = np.random.default_rng(42)
        n_per_group = 100
        probs_a = rng.uniform(0.55, 0.95, size=n_per_group)
        probs_b = rng.uniform(0.15, 0.60, size=n_per_group)
        y_prob = np.concatenate([probs_a, probs_b])
        y_true = (y_prob > 0.5).astype(int)
        groups = np.array(["A"] * n_per_group + ["B"] * n_per_group)

        flags_unc = fairness_aware_capacity_flags(y_prob, groups, capacity_frac=0.20, alpha=0.0)
        flags_fair = fairness_aware_capacity_flags(
            y_prob, groups, capacity_frac=0.20, alpha=1.0, mode="demographic_parity"
        )

        # Exact capacity budget must be preserved: 20% of 200 = 40 slots.
        self.assertEqual(int(flags_unc.sum()), 40)
        self.assertEqual(int(flags_fair.sum()), 40)

        _, sum_unc = group_fairness_audit(y_true, y_prob, flags_unc, groups)
        _, sum_fair = group_fairness_audit(y_true, y_prob, flags_fair, groups)

        self.assertLess(
            sum_fair["demographic_parity_diff"],
            sum_unc["demographic_parity_diff"],
        )
        self.assertAlmostEqual(sum_fair["demographic_parity_diff"], 0.0)


if __name__ == "__main__":
    unittest.main()
