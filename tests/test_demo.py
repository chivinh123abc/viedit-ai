"""No production student records needed for the allocation and validation tests."""
import unittest
from unittest.mock import patch

from src.demo_api import allocate, simulate
from src.export_demo_data import top_five
import pandas as pd


class TestDemo(unittest.TestCase):
    def test_api_filters_and_rates(self):
        data = {"group_base_rates": {"gender": {"A": .2, "B": .8}}, "students": [
            dict(id=str(i), term="2014B", groups={"gender": "A" if i<10 else "B"},
                 courses=[dict(module="AAA", score=.99-.01*i, y=0),
                          dict(module="CCC", score=.1+.01*i, y=1)])
            for i in range(20)]}
        with patch("src.demo_api.cohort", return_value=data):
            def choose(mode, module="all", alpha=1):
                return allocate(8, "2014B", module, 20, mode, "gender", alpha)
            self.assertEqual(choose("unconstrained")["ids"], ["0", "1", "2", "3"])
            self.assertEqual(choose("demographic_parity")["ids"], ["0", "1", "10", "11"])
            chosen = choose("equal_opportunity")
            self.assertEqual(chosen["ids"], ["0", "10", "11", "12"])
            self.assertEqual(chosen["precision"], 1)
            self.assertEqual(choose("unconstrained", "CCC")["ids"], ["16", "17", "18", "19"])
            for s in data["students"]:
                s["courses"][0]["y"] = 1
                s["courses"][1]["y"] = 0
            self.assertEqual(choose("equal_opportunity")["ids"], chosen["ids"])
            with self.assertRaises(ValueError):
                choose("invalid")

    def test_impossible_scenario_rejected(self):
        for clicks, days in [(0, 1), (100, 17), (-2, 2)]:
            with self.assertRaises(ValueError):
                simulate(8, clicks, 1, 65, days)

    def test_top_five_uses_magnitude_and_sign(self):
        cols = ["region", "age_band", "gender", "disability", "imd_band", "studied_credits"]
        top = top_five(pd.DataFrame([[.02, -.8, .5, .1, .12, -.15]], columns=cols))[0]
        self.assertEqual(len(top), 5)
        self.assertEqual(top[0], ["age_band", -.8])
        self.assertNotIn("region", dict(top))
