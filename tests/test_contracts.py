import json
import unittest
from pathlib import Path

from pydantic import ValidationError

from src.contracts import EditCase

SAMPLE = Path(__file__).resolve().parents[1] / "schemas" / "contract-example.json"


class ContractTests(unittest.TestCase):
    def test_unicode_round_trip(self):
        payload = SAMPLE.read_bytes()
        case = EditCase.model_validate_json(payload)
        self.assertIn("「谁把月亮画在伞上了？」", case.src)
        self.assertEqual(case.speaker, "Tiểu Vũ")
        self.assertIsNone(case.listener)
        self.assertEqual(json.loads(case.model_dump_json()), json.loads(payload))

    def test_title(self):
        case = EditCase(schema_version="1.0", work_id="en_demo", segment_id="s001",
                        task="title", case_id="en_demo-T1", src="A Moon on My Umbrella")
        self.assertIsNone(case.speaker)

    def test_invalid_payload_reports_field(self):
        sample = json.loads(SAMPLE.read_bytes())
        for field, bad in [
            ("schema_version", "2.0"), ("schema_version", 1.0),
            ("work_id", 1), ("segment_id", 2), ("case_id", 3),
            ("work_id", ""), ("segment_id", "s000"), ("segment_id", "s1"),
            ("case_id", "zh_demo_01-D1-D2"), ("case_id", "other-D1"), ("case_id", "zh_demo_01-T1"),
            ("case_id", "zh_demo_01-D0"), ("task", "other"),
            ("src", "  "), ("speaker", False), ("unknown", "extra"),
        ]:
            with self.subTest(field=field, value=bad):
                payload = json.dumps({**sample, field: bad})
                with self.assertRaises(ValidationError) as error:
                    EditCase.model_validate_json(payload)
                self.assertIn((field,), [e["loc"] for e in error.exception.errors()])

    def test_required_fields(self):
        sample = json.loads(SAMPLE.read_bytes())
        for field in ("schema_version", "work_id", "segment_id", "case_id", "task", "src"):
            with self.subTest(field=field):
                incomplete = sample.copy()
                del incomplete[field]
                with self.assertRaises(ValidationError) as error:
                    EditCase.model_validate(incomplete)
                self.assertEqual(error.exception.errors()[0]["loc"], (field,))
