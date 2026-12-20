import unittest
from phipropulsion.refinement import sweep,resolution,reflection_probe,time_refinement


class RefinementTests(unittest.TestCase):
    def test_time_integrated_second_order(self):
        r=sweep((16,32,64))
        self.assertTrue(r["fine_gate_passed"])
        self.assertTrue(all(1.8<=p<=2.2 for p in r["observed_order"]))
        self.assertEqual(len(r["rows"]),3)

    def test_feature_gap_and_wave_resolution_independent(self):
        self.assertFalse(resolution(.03,.005,.1,512)["qualified"])
        self.assertTrue(resolution(.03,.02,.1,512)["qualified"])
        with self.assertRaises(ValueError): resolution(.03,.01,float("nan"),512)

    def test_normal_incidence_probe_not_open_certification(self):
        r=reflection_probe(48)
        self.assertLess(r["sponge_reflected_signal_proxy"],r["closed_reflected_signal_proxy"])
        self.assertEqual(r["status"],"UNRESOLVED_OPEN_VALIDATION")

    def test_independent_temporal_refinement(self):
        t=time_refinement()
        self.assertTrue(all(1.95<x<2.05 for x in t["orders"]))
