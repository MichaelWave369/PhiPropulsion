from pathlib import Path
import hashlib
import json
import tempfile
import unittest
from phipropulsion.campaign import preview


class CampaignTests(unittest.TestCase):
    def test_bounded_reproduction_and_no_false_ranking(self):
        with tempfile.TemporaryDirectory() as tmp:
            w,a=preview(Path(tmp)/"first")
            w2,b=preview(Path(tmp)/"independent")
            self.assertEqual(w,w2);self.assertEqual(a,b)
            self.assertEqual(w["sha256"],hashlib.sha256(w["payload"].encode()).hexdigest())
            data=json.loads(w["payload"])
            self.assertEqual(len(data["runs"]),28)
            self.assertEqual(len({r["run_id"] for r in data["runs"]}),28)
            self.assertTrue(data["runs"][0]["field"])
            self.assertEqual(a["confirmatory_comparisons"],0)
            self.assertTrue(all(row["field"] is None for row in data["runs"][1:]))

    def test_approved_pilot_cli_shape(self):
        from phipropulsion.__main__ import read_queue
        root=Path(__file__).resolve().parents[1]
        self.assertEqual(len(read_queue(root/"examples/scalar-queue.json")),2)
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/"bad.json"
            dest.write_text('{"schema":"phipropulsion.pilot-queue.v1","jobs":[],"jobs":[]}')
            with self.assertRaises(ValueError): read_queue(dest)
