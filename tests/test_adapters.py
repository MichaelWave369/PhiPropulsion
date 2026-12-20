import unittest
from phipropulsion.adapters import request,PROFILES,SCHEMA
from phipropulsion.orchestrator import canonical,sha

class AdapterTests(unittest.TestCase):
    def test_profiles_are_mock_or_unavailable_only(self):
        self.assertEqual(len(PROFILES),6)
        for name,operation in PROFILES.items():
            for mode,expected in (("MOCK","MOCK"),("LIVE","UNAVAILABLE")):
                x=dict(schema=SCHEMA,target=name,operation=operation,digest="f"*64,mode=mode)
                r=request(x,sha(canonical(x)))
                self.assertEqual(r["status"],expected)
                self.assertFalse(r["remote_response_observed"])
                self.assertEqual(r["authority"],"none")

    def test_invalid_scope_digest_and_execute_fields(self):
        x=dict(schema=SCHEMA,target="PhiGenesis",operation="formation",digest="0"*64,mode="MOCK")
        for invalid in ({**x,"command":"anything"},{**x,"schema":"v2"},{**x,"operation":"dispatch"}):
            with self.assertRaises(ValueError): request(invalid,sha(canonical(invalid)))
        with self.assertRaises(ValueError): request(x,"f"*64)
