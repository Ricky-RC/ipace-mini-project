import hashlib
import tempfile
import unittest
from pathlib import Path

from pace_desk.agent.draft import generate
from pace_desk.agent.schema import TYPES, validate
from pace_desk.evaluation.cases import dataset
from pace_desk.evaluation.judge_check import dataset as judge_dataset
from pace_desk.evaluation.metrics import gate
from pace_desk.evaluation.reporting import recompute
from pace_desk.primitives import Failure, dumps
from pace_desk.records import VERSION, write_json
from pace_desk.review import RUBRIC


class OfflineEngineeringTests(unittest.TestCase):
    def test_draft_validation_rejects_malformed_output(self):
        valid = generate("Question", "How do I update my address?")["output"]
        self.assertEqual(validate(dumps(valid)), valid)
        for raw in ('{"case_type":', '{"case_type":"OTHER"}',
                    dumps({**valid, "confidence": True}),
                    dumps(valid)[:-1] + ',"summary":"duplicate"}'):
            with self.subTest(raw=raw):
                with self.assertRaisesRegex(Failure, "^malformed_output$"):
                    validate(raw)

    def test_confirmed_severe_error_vetoes_an_eligible_candidate(self):
        values = dict(attempted=30, valid=30, A=30, P=30, urgent_found=6,
                      refusals_achieved=2, refusals_pending=0, refusals_expected=2,
                      G=30, judge_pending_first=0, Q=120, brier=0.01,
                      p95_s=1, measured_latency=30, mean_cny=0.001, measured_cost=30,
                      critical_confirmed=0, critical_unknown=0, review_pending=0)
        self.assertEqual(gate(values, True, "passed")["status"], "eligible")
        values["critical_confirmed"] = 1
        self.assertEqual(gate(values, True, "passed"), {
            "status": "ineligible", "failures": ["confirmed critical"], "pending": [],
        })

    def test_frozen_benchmark_inputs_reject_duplicate_case_identity(self):
        rows = [dict(id=f"synthetic-{index}", sender="Test sender", subject="Question",
                     email="Please help.", case_type=case_type, priority="NORMAL",
                     reason="Synthetic case", group="", facts=[], must=[], avoid=[], tags=[],
                     repeat=False, audit=False, refuse=False)
                for index, case_type in enumerate(TYPES)]
        blob = "\n".join(map(dumps, rows)).encode("utf-8")
        self.assertEqual(dataset(blob, "dev"), rows)
        rows[-1]["id"] = rows[0]["id"]
        blob = "\n".join(map(dumps, rows)).encode("utf-8")
        with self.assertRaisesRegex(Failure, "^invalid_dev$"):
            dataset(blob, "dev")

    def test_independent_judge_rejects_invalid_frozen_inputs(self):
        with self.assertRaisesRegex(Failure, "^invalid_data$"):
            judge_dataset(b'{}\n')

    def test_offline_recompute_rejects_altered_frozen_golden_input(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]) as directory:
            root = Path(directory)
            hashes = {}
            for split, priorities in (("dev", ("NORMAL",)),
                                      ("golden", ("URGENT", "LOW", "NORMAL", "NORMAL", "NORMAL"))):
                rows = [dict(id=f"{split}-{case_type}-{index}", sender="Test sender",
                             subject="Question", email="Please help.", case_type=case_type,
                             priority=priority, reason="Synthetic case", group="", facts=[],
                             must=[], avoid=[], tags=[], repeat=split == "golden" and index == 0,
                             audit=split == "golden" and index == 0, refuse=False)
                        for case_type in TYPES for index, priority in enumerate(priorities)]
                path = root / f"{split}.jsonl"
                path.write_bytes(("\n".join(map(dumps, rows)) + "\n").encode("utf-8"))
                hashes[split] = hashlib.sha256(path.read_bytes()).hexdigest()
            write_json(root / "manifest.json", {
                "version": VERSION, "rubric": RUBRIC, "mode": "live", "kind": "evaluate",
                "run_id": "synthetic", "status": "incomplete", "data_hashes": hashes,
                "config": {"candidates": ["synthetic-a", "synthetic-b"], "judge": "synthetic-judge"},
            })
            self.assertEqual(recompute(root)["integrity"]["status"], "incomplete")

            golden = root / "golden.jsonl"
            golden.write_bytes(golden.read_bytes().replace(b"Synthetic case", b"Altered case", 1))
            with self.assertRaisesRegex(Failure, "^dataset_hash_mismatch$"):
                recompute(root)
