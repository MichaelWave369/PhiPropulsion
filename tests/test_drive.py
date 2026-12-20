import unittest
import numpy as np
from phipropulsion.drive import drive,simulate
from phipropulsion.field_storage import pack,unpack


class DriveTests(unittest.TestCase):
    def test_profiles_seed_and_closed_window(self):
        for kind in ("tone","pulse","broadband"):
            a=drive(32,kind,7); b=drive(32,kind,7)
            np.testing.assert_array_equal(a(0.35),b(0.35))
            self.assertEqual(np.sum(abs(a(-0.3))),0)
        self.assertFalse(np.array_equal(drive(32,"broadband",7)(.35),drive(32,"broadband",8)(.35)))

    def test_measured_target_and_fixed_label(self):
        fixed=simulate(16,kind="pulse")
        m=simulate(16,kind="pulse",mode="matched_work")
        self.assertEqual(fixed["source"]["classification"],"fixed")
        self.assertTrue(m["source"]["accepted"])
        self.assertAlmostEqual(m["source"]["achieved_W_plus_J"],.0001,places=8)
        self.assertTrue(m["receipt"]["conservation_passed"])
        with self.assertRaises(ValueError): simulate(16,mode="matched_work",target=0)

    def test_small_npz_round_trip_and_tamper(self):
        field=np.eye(16)
        raw,sha=pack(field)
        np.testing.assert_array_equal(unpack(raw,sha),field)
        with self.assertRaises(ValueError): unpack(raw+b'x',sha)
        with self.assertRaises(ValueError): pack(np.array([[float('nan')]]))
