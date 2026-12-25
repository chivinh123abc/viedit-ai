"""Unit tests verifying leakage-free cohort filtering and weekly feature construction."""

from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from src.features import build_horizon_dataset, get_feature_groups


def _make_synthetic_tables() -> dict[str, pd.DataFrame]:
    """Create a small deterministic synthetic OULAD-like dataset with edge cases."""
    courses = pd.DataFrame(
        {
            "code_module": ["AAA"],
            "code_presentation": ["2013J"],
            "module_presentation_length": [240],
        }
    )
    student_info = pd.DataFrame(
        {
            "code_module": ["AAA", "AAA", "AAA"],
            "code_presentation": ["2013J", "2013J", "2013J"],
            "id_student": [1, 2, 3],
            "gender": ["M", "F", "M"],
            "region": ["London", "Scotland", "Wales"],
            "highest_education": ["HE Qualification", "A Level or Equivalent", "Lower Than A Level"],
            "imd_band": ["10-20%", "80-90%", np.nan],
            "age_band": ["0-35", "35-55", "0-35"],
            "num_of_prev_attempts": [0, 1, 0],
            "studied_credits": [60, 120, 60],
            "disability": ["N", "N", "Y"],
            "final_result": ["Pass", "Withdrawn", "Withdrawn"],
        }
    )
    # Student 3 withdrew at day 20 (BEFORE week 4 cutoff day 28) -> MUST be excluded.
    # Student 2 withdrew at day 40 (AFTER week 4 cutoff day 28) -> MUST stay active at week 4.
    student_reg = pd.DataFrame(
        {
            "code_module": ["AAA", "AAA", "AAA"],
            "code_presentation": ["2013J", "2013J", "2013J"],
            "id_student": [1, 2, 3],
            "date_registration": [-15.0, 3.0, -5.0],
            "date_unregistration": [np.nan, 40.0, 20.0],
        }
    )
    assessments = pd.DataFrame(
        {
            "code_module": ["AAA", "AAA", "AAA"],
            "code_presentation": ["2013J", "2013J", "2013J"],
            "id_assessment": [101, 102, 103],
            "assessment_type": ["TMA", "TMA", "Exam"],
            "date": [21.0, 60.0, 240.0],  # 101 due <= 28; 102 due > 28 (future!); 103 Exam
            "weight": [20.0, 30.0, 50.0],
        }
    )
    # Include future submissions (day 55, day 240) to prove they are strictly ignored at week 4.
    student_assessment = pd.DataFrame(
        {
            "id_assessment": [101, 102, 103, 101],
            "id_student": [1, 1, 1, 2],
            "date_submitted": [19, 55, 240, 35],  # Student 2 submitted 101 at day 35 (> 28!)
            "is_banked": [0, 0, 0, 0],
            "score": [80.0, 95.0, 99.0, 30.0],
        }
    )
    vle = pd.DataFrame(
        {
            "id_site": [10, 20],
            "code_module": ["AAA", "AAA"],
            "code_presentation": ["2013J", "2013J"],
            "activity_type": ["oucontent", "quiz"],
            "week_from": [0.0, 2.0],
            "week_to": [4.0, 4.0],
        }
    )
    # Include pre-course click (day -3), in-window clicks, and a FUTURE click (day 50).
    student_vle = pd.DataFrame(
        {
            "code_module": ["AAA"] * 6,
            "code_presentation": ["2013J"] * 6,
            "id_student": [1, 1, 1, 1, 2, 3],
            "id_site": [10, 10, 20, 10, 10, 10],
            "date": [-3, 5, 25, 50, 10, 5],
            "sum_click": [4, 10, 6, 999, 2, 50],
        }
    )
    return {
        "courses": courses,
        "studentInfo": student_info,
        "studentRegistration": student_reg,
        "assessments": assessments,
        "studentAssessment": student_assessment,
        "vle": vle,
        "studentVle": student_vle,
    }


class TestLeakageFreeFeatures(unittest.TestCase):
    def test_excludes_prior_withdrawal_and_blocks_future_leakage(self) -> None:
        tables = _make_synthetic_tables()
        df_w4 = build_horizon_dataset(tables, horizon_week=4)

        # Student 3 withdrew at day 20 <= 28 so only students 1 and 2 remain active.
        self.assertEqual(sorted(df_w4["id_student"].tolist()), [1, 2])

        s1 = df_w4.loc[df_w4["id_student"] == 1].iloc[0]
        s2 = df_w4.loc[df_w4["id_student"] == 2].iloc[0]

        # Future click (999 at day 50) MUST NOT leak into week 4 clicks (10 + 6 = 16).
        self.assertEqual(s1["vle_total_clicks"], 16.0)
        self.assertEqual(s1["vle_pre_clicks"], 4.0)
        self.assertEqual(s1["vle_days_since_last_click"], 3.0)  # 28 - 25

        # Future assessment (102 score 95, 103 Exam score 99) MUST NOT leak into week 4.
        self.assertEqual(s1["assess_n_due"], 1)
        self.assertEqual(s1["assess_n_submitted"], 1)
        self.assertAlmostEqual(s1["assess_mean_score"], 80.0)
        self.assertAlmostEqual(s1["assess_mean_days_before_due"], 2.0)  # 21 - 19

        # Student 2 submitted assessment 101 at day 35 (> 28) -> appears missed at week 4!
        self.assertEqual(s2["assess_n_due"], 1)
        self.assertEqual(s2["assess_n_submitted"], 0)
        self.assertEqual(s2["assess_n_missed_due"], 1)
        self.assertEqual(s2["assess_has_score"], 0)
        self.assertEqual(s2["at_risk"], 1)
        self.assertEqual(s1["at_risk"], 0)

    def test_feature_groups_cover_modalities(self) -> None:
        tables = _make_synthetic_tables()
        df_w4 = build_horizon_dataset(tables, horizon_week=4)
        groups = get_feature_groups(df_w4)
        for key in ("demo_reg", "assessments", "vle", "peer_relative"):
            self.assertGreater(len(groups[key]), 0, f"Empty feature group: {key}")


if __name__ == "__main__":
    unittest.main()
