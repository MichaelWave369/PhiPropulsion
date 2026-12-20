import copy
import unittest

import numpy as np

from phipropulsion.ledger import run_ledger, verify_receipt


class LedgerTests(unittest.TestCase):
    def test_closed_nonuniform_material_and_zero_normalizer(self):
        n=20
        rng=np.random.default_rng(42)
        for bc in ("dirichlet","neumann"):
            r=run_ledger(n,120,.01,initial=.001*rng.normal(size=(n,n)),
                         velocity=.001*rng.normal(size=(n,n)),
                         mass=1+rng.random((n,n)),stiffness=1+rng.random((n,n)),boundary=bc)
            self.assertLess(r["receipt"]["relative_residual"],1e-10)
            self.assertEqual(r["receipt"]["terms_J"]["Q_out"],0)
            self.assertTrue(verify_receipt(r["receipt"],r["samples"],manifest=r["manifest"],field=r["field"]))
        z=run_ledger(8,8,.02)
        self.assertEqual(z["receipt"]["normalization_mode"],"absolute_floor")
        self.assertEqual(z["receipt"]["residual_J"],0)

    def test_forced_damped_partition_and_signed_work(self):
        n=12
        rec=np.zeros((n,n));rec[:4,:]=.12
        sponge=np.zeros((n,n));sponge[-4:,:]=.03
        r=run_ledger(n,300,.02,force=lambda t: np.sin(2*t),
                     damping=rec+sponge+.2,receiver_damping=rec,sponge_damping=sponge)
        t=r["receipt"]["terms_J"]
        self.assertLess(r["receipt"]["relative_residual"],1e-10)
        self.assertTrue(all(t[k]>0 for k in ("W_plus","W_minus","D_receiver","D_medium","D_sponge")))

    def test_tampering_stale_and_invalid(self):
        r=run_ledger(8,20,.02,initial=.001)
        for mutation in ("missing","nan","changed"):
            s=list(copy.deepcopy(r["samples"]))
            if mutation=="missing":
                s[0].pop("Q_out")
            elif mutation=="nan":
                s[0]["W"]=float("nan")
            else:
                s[0]["W"]+=1
            self.assertFalse(verify_receipt(r["receipt"],s))
        self.assertFalse(verify_receipt(r["receipt"],r["samples"],field=r["field"]+1))
        self.assertFalse(verify_receipt(r["receipt"],r["samples"],manifest={**r["manifest"],"n":10}))
        with self.assertRaises(ValueError):
            run_ledger(8,10,.02,damping=.1,receiver_damping=.2)
