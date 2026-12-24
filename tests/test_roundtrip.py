import json
import sys
import tempfile
import unittest
from pathlib import Path

from src.roundtrip import assemble_drafts

ROOT = Path(__file__).resolve().parents[1]
SERVICE = ROOT / "ai-service"


class AssemblyTests(unittest.TestCase):
    def test_rejects_missing_extra_and_duplicate_responses(self):
        keys = [("demo_en", "s001"), ("demo_zh", "s001")]
        first = {"work_id": "demo_en", "segment_id": "s001", "status": "ok", "draft_vi": "Một."}
        outside = {**first, "segment_id": "s002"}
        second = {"work_id": "demo_zh", "segment_id": "s001", "status": "error", "error": "mock_error"}
        for responses, error in [
            ([first], "Thiếu"),
            ([first, outside, second], "ngoài lô"),
            ([first, first, second], "trùng"),
            ([first, {**second, "draft_vi": "Sai."}], "lỗi không hợp lệ"),
        ]:
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                assemble_drafts(keys, responses)
        result = assemble_drafts(keys, [second, first])
        self.assertEqual(result.ordered, (first, second))
        self.assertEqual(result.failures, (second,))

    def test_missing_source_items_are_not_guessed(self):
        with self.assertRaisesRegex(ValueError, "s003"):
            assemble_drafts([("demo", "s003")], [])


@unittest.skipUnless(
    (ROOT / "backend/io/segments.py").is_file() and (SERVICE / "ai_service/translate/mock.py").is_file(),
    "Cần checkout B13 trong backend và B14 trong ai-service.",
)
class RoundTripTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(SERVICE))
        cls.addClassCleanup(sys.path.remove, str(SERVICE))

    def test_two_txt_files_reassemble_three_times_with_failed_slot(self):
        from ai_service.translate.mock import load_mock_pairs, translate_batch
        from backend.io.read_document import read_document
        from backend.io.segments import build_segments

        pairs = load_mock_pairs(SERVICE / "tests/fixtures/mock_pairs.json")
        for language, work in (("en", "en_demo_tach"), ("zh", "zh_demo_den")):
            with self.subTest(language=language), tempfile.TemporaryDirectory() as temp:
                document = read_document(ROOT / f"fixtures/text/{language}.txt")
                segments = build_segments(document, work)
                requests = [
                    {"work_id": item.work_id, "segment_id": item.segment_id, "src": item.text}
                    for item in segments
                ]
                source_order = [(row["work_id"], row["segment_id"]) for row in requests]
                self.assertEqual(len(source_order), 8)
                self.assertTrue(all(key in pairs for key in source_order[:3]))
                # B14 has three hand-written pairs per file. For the rest, use unique
                # test-only values so the full eight-segment path can be checked.
                batch_pairs = dict(pairs)
                for key, request in zip(source_order, requests, strict=True):
                    if key not in batch_pairs:
                        batch_pairs[key] = {**request, "draft_vi": f"Kiểm thử {work}/{key[1]}."}
                failed_key = (work, "s002")
                responses = translate_batch(requests, batch_pairs, reverse_response=True, fail_key=failed_key)
                self.assertEqual(
                    [(row["work_id"], row["segment_id"]) for row in responses],
                    list(reversed(source_order)),
                )
                assembly = assemble_drafts(source_order, responses)
                drafts_file, failures_file = (Path(temp) / file for file in ("drafts.json", "failures.json"))
                def save(path, rows):
                    path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")

                for cycle in range(3):
                    with self.subTest(cycle=cycle + 1):
                        save(drafts_file, assembly.drafts)
                        save(failures_file, assembly.failures)
                        drafts = json.loads(drafts_file.read_bytes())
                        failures = json.loads(failures_file.read_bytes())
                        self.assertEqual(len(drafts), 7)
                        self.assertEqual(len(failures), 1)
                        self.assertEqual(failures[0]["error"], "simulated_failure")
                        assembly = assemble_drafts(source_order, [*drafts, *failures])
                        actual = [(row["work_id"], row["segment_id"]) for row in assembly.ordered]
                        self.assertEqual(actual, source_order)
                        self.assertEqual((failures[0]["work_id"], failures[0]["segment_id"]), failed_key)
                        self.assertTrue(all(row["mock"] is True for row in assembly.ordered))
                        for row in assembly.drafts:
                            self.assertEqual(row["draft_vi"], batch_pairs[row["work_id"], row["segment_id"]]["draft_vi"])
