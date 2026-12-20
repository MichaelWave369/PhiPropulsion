import copy
import json
from pathlib import Path
import unittest

import numpy as np

from phipropulsion.analysis import (AnalysisError, freeze_protocol, holm,
                                  load_fraction, paired_effect, spectrum,
                                  spectrum_svg, verify_protocol)


PROTOCOL = json.loads((Path(__file__).resolve().parents[1] / "experiments/phip001/smoke-analysis.json").read_text())


def pair(i, difference, *, status="VALID", split="holdout", seed=42, bound=0.005):
    return {"pair_id": str(i), "candidate": 0.3 + difference, "baseline": 0.3,
            "status": status, "split": split, "replicate_seed": seed,
            "numerical_uncertainty_bound": bound}


class SpectralTests(unittest.TestCase):
    def test_analytic_harmonic_and_known_gain_phase(self):
        t = np.arange(1024, dtype=np.float64)/256
        x = np.sin(2*np.pi*16*t)
        y = 0.004 * np.sin(2*np.pi*16*t + np.pi/4)
        r = spectrum(y, 1/256, drive=x, band=(12, 20))
        p = 64
        self.assertAlmostEqual(r["bin_resolution_hz"], 0.25)
        self.assertAlmostEqual(r["nyquist_hz"], 128)
        self.assertAlmostEqual(r["response_amplitudes"][p], 0.004, places=8)
        self.assertAlmostEqual(r["transfer_magnitude"][p], 0.004, places=8)
        self.assertAlmostEqual(r["transfer_phase_rad"][p], np.pi/4, places=6)
        self.assertEqual(r["window"], "hann")
        self.assertIn("Scalar amplitude (m)", spectrum_svg(r))

    def test_unsupported_peaks_and_underresolved_band(self):
        r = spectrum(np.zeros(32), 0.01, drive=np.zeros(32))
        self.assertTrue(all(v is None for v in r["transfer_magnitude"]))
        self.assertIsNone(r["peak"])
        self.assertEqual(r["peak_status"], "NO_RESOLVABLE_PEAK")
        u = np.sin(2*np.pi*8*np.arange(256)/128)
        reflected = spectrum(u, 1/128, band=(7.9, 8.1))
        self.assertIsNone(reflected["peak"])
        with self.assertRaises(AnalysisError):
            spectrum(np.zeros(16), 0.1, band=(3, 6))

    def test_reject_malformed_traces(self):
        for samples, dt in (([True]*16, 1), ([float("nan")]*16, 1),
                            ([[1.0]] * 16, 1), ([1.0]*16, 0),
                            ([1.0]*7, 1), ([1.0]*16, True)):
            with self.subTest(samples=samples[:2], dt=dt), self.assertRaises(AnalysisError):
                spectrum(samples, dt)
        with self.assertRaises(AnalysisError):
            spectrum(np.zeros(16), 1, drive=np.zeros(32))


class ComparisonTests(unittest.TestCase):
    def test_work_metric_is_not_defined_at_zero_positive_work(self):
        self.assertAlmostEqual(load_fraction(0.02, 0.1), 0.2)
        for d, w in [(1, 0), (1, -1), (-1, 1), (1, float("nan")), (False, 1)]:
            with self.subTest(d=d,w=w), self.assertRaises(AnalysisError):
                load_fraction(d, w)

    def test_bootstrap_excludes_ineligible_rows_and_frozen_train(self):
        rows = [pair(i, d, seed=seed) for i,(d,seed) in enumerate(zip([.05,.06,.07], PROTOCOL["holdout_seeds"]))]
        rows += [pair("train", .5, seed=PROTOCOL["train_seeds"][0], split="train"),
                 pair("invalid", .5, status="INVALID_NUMERICS"),
                 pair("unresolved", .5, status="UNRESOLVED_RESOLUTION"),
                 pair("alias", .5, status="ALIAS")]
        opts = dict(margin=.02, seed=73, protocol=PROTOCOL, protocol_digest=freeze_protocol(PROTOCOL))
        got = paired_effect(rows, **opts)
        self.assertEqual(got, paired_effect(list(reversed(rows)), **opts))
        self.assertEqual(got["included"], 3)
        self.assertEqual(len(got["excluded"]), 4)
        self.assertAlmostEqual(got["mean_effect"], .06)
        self.assertEqual(got["classification"], "VALID_ADVANTAGE")
        with self.assertRaises(AnalysisError):
            paired_effect(rows + [pair("repeat", .05)], **opts)
        with self.assertRaises(AnalysisError):
            paired_effect([pair("wrong", .1, seed=PROTOCOL["train_seeds"][0])], **opts)

    def test_deterministic_envelope_and_nonfabricated_interval(self):
        got = paired_effect([pair(1,.001,bound=.003)], margin=.02, stochastic=False)
        self.assertEqual(got["classification"], "VALID_EQUIVALENT")
        self.assertNotIn("confidence", got)
        self.assertEqual(paired_effect([pair(1,.04,bound=.05)], margin=.02,
                                       stochastic=False)["classification"], "VALID_INCONCLUSIVE")
        self.assertEqual(paired_effect([pair(1,-.06)], margin=.02,
                                       stochastic=False)["classification"], "VALID_NO_ADVANTAGE")
        self.assertEqual(paired_effect([pair(1,.1)], margin=.02)["classification"], "VALID_INCONCLUSIVE")
        self.assertEqual(paired_effect([pair(1,.1,status="DEFERRED")], margin=.02)["classification"], "NOT_EXECUTED")
        with self.assertRaises(AnalysisError):
            paired_effect([pair(1,.1), pair(1,.2)], margin=.02)

    def test_holm_frozen_protocol_and_stale_digest(self):
        adjusted = holm({"a": .01, "b": .025, "c": .07, "d": .9})
        for k,v in {"a":.04,"b":.075,"c":.14,"d":.9}.items():
            self.assertAlmostEqual(adjusted[k], v)
        orig = freeze_protocol(PROTOCOL)
        self.assertEqual(len(orig), 64)
        self.assertTrue(verify_protocol(dict(reversed(list(PROTOCOL.items()))), orig))
        changed = copy.deepcopy(PROTOCOL)
        changed["margin"] = 0.03
        self.assertFalse(verify_protocol(changed, orig))
        changed["train_seeds"].append(changed["holdout_seeds"][0])
        with self.assertRaises(AnalysisError):
            freeze_protocol(changed)
