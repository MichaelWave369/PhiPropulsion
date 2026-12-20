import unittest
from phipropulsion.interface import probe


class InterfaceTests(unittest.TestCase):
    def test_scalar_phase_and_interface_impedance(self):
        r=probe()
        self.assertLess(r["measured_peak_proxy"],0)
        self.assertLess(r["absolute_error"],.025)
