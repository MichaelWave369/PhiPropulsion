import json
import subprocess
import sys
from pathlib import Path
import unittest


class ScopeTests(unittest.TestCase):
    def test_scope_does_not_grant_technology(self):
        a=json.loads(subprocess.check_output([sys.executable,"-m","phipropulsion","scope"]))
        self.assertEqual(a["authority"],"none")
        self.assertFalse(a["physical_thrust"])
        self.assertEqual(a["maxwell"],"deferred")

    def test_manifest_boundaries_and_license(self):
        root=Path(__file__).resolve().parents[1]
        contract=json.loads((root/"schemas/manifest-v1.json").read_text())
        self.assertFalse(contract["additionalProperties"])
        self.assertIn("MIT License",(root/"LICENSE").read_text())
