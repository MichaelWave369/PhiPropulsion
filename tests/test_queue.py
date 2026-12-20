import tempfile
from pathlib import Path
import unittest
from phipropulsion.orchestrator import run_queue


class QueueTests(unittest.TestCase):
    def test_cancel_resume_and_corruption(self):
        jobs=[dict(n=16,kind="pulse",seed=i,mode="fixed") for i in (1,2)]
        calls=iter((False,True))
        with tempfile.TemporaryDirectory() as temp:
            result=run_queue(temp,jobs,cancel=lambda:next(calls))
            self.assertEqual(result["state"],"cancelled_between_members")
            self.assertEqual(len(result["receipts"]),1)
            resumed=run_queue(temp,jobs)
            self.assertEqual(resumed["state"],"complete")
            self.assertEqual(resumed["receipts"][0],result["receipts"][0])
            self.assertEqual(run_queue(temp,jobs),resumed)
            import json
            sensor=Path(temp)/resumed["receipts"][0]["identity"]/"sensor.json"
            frames=json.loads(sensor.read_text())["frames"]
            self.assertEqual([f["time_s"] for f in frames],[0,.5,1,1.5,2])
            path=Path(temp)/resumed["receipts"][0]["identity"]/"field.npz"
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError): run_queue(temp,jobs)

    def test_invalid_and_small_budget_fail_before_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)/"refused"
            job=dict(n=16,kind="pulse",seed=1,mode="fixed")
            with self.assertRaises(ValueError): run_queue(root,[job],disk_cap=9)
            self.assertFalse(root.exists())
            with self.assertRaises(ValueError): run_queue(root,[{**job,"n":2048}])
            self.assertFalse(root.exists())
