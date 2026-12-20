import unittest

import numpy as np

from phipropulsion.solver import make_operator, solve


def mode(n, p=1, q=1):
    x = (np.arange(n) + .5) / n
    return np.sin(p*np.pi*x[:, None]) * np.sin(q*np.pi*x[None, :])


class ScalarSolverTests(unittest.TestCase):
    def test_discrete_dirichlet_mode(self):
        n, dt, steps = 24, .015, 100
        lam = 4*n*n*(np.sin(np.pi/(2*n))**2+np.sin(np.pi/n)**2)
        phase = np.arccos(1-(dt*dt/2)*lam)
        initial = mode(n, 1, 2)
        final = solve(n, steps, dt, initial=initial)
        np.testing.assert_allclose(final, initial*np.cos(steps*phase), atol=2e-13)

    def test_smooth_continuum_convergence(self):
        errors = []
        for n in (32, 64, 128):
            t, steps = .25, n
            a = mode(n)
            result = solve(n, steps, t/steps, initial=a)
            truth = a*np.cos(np.pi*np.sqrt(2)*t)
            errors.append(float(np.linalg.norm(result-truth)/np.linalg.norm(truth)))
        self.assertLess(errors[-1], 1e-3)
        self.assertTrue(all(1.8 <= np.log2(a/b) <= 2.2 for a,b in zip(errors, errors[1:])))

    def test_manufactured_force_with_nonzero_initial_velocity(self):
        n, dt, steps = 48, .004, 140
        w, damping = 2.5, .1
        a = mode(n, 1, 2)
        amp = lambda t: np.cos(w*t) + .3*np.sin(w*t)
        vel = lambda t: w*(-np.sin(w*t)+.3*np.cos(w*t))
        f = lambda t: a*((5*np.pi**2-w*w)*amp(t) + damping*vel(t))
        final = solve(n, steps, dt, damping=damping, initial=a, velocity=.3*w*a, force=f)
        truth = a*amp(steps*dt)
        self.assertLess(float(np.linalg.norm(final-truth)/np.linalg.norm(a)), .002)

    def test_neumann_constant_symmetry_and_cfl(self):
        n=12
        self.assertTrue(np.array_equal(solve(n, 50, .02, boundary="neumann", initial=.75),
                                       np.full((n,n), .75)))
        rng = np.random.default_rng(4)
        a,b = rng.normal(size=(2,n,n))
        for boundary in ("neumann", "dirichlet"):
            op=make_operator(n, mass=1+rng.random((n,n)),
                             stiffness=1+rng.random((n,n)), boundary=boundary)
            self.assertAlmostEqual(float(np.sum(a*op.apply(b))), float(np.sum(op.apply(a)*b)), places=10)
            self.assertGreaterEqual(float(np.sum(a*op.apply(a))), 0)
        with self.assertRaisesRegex(ValueError, "CFL"):
            solve(n,20,.1)
        for inputs in ({"mass":0}, {"stiffness":np.nan}, {"damping":-1}, {"boundary":"open"}):
            with self.subTest(inputs=inputs),self.assertRaises(ValueError):
                solve(n,20,.02,**inputs)

    def test_snapshot_timing_and_owned_state(self):
        received=[]
        def observer(step,t,u):
            received.append((step,t,u.flags.writeable))
            u.flags.writeable=True
            u[:]=5
        result=solve(8,3,.02,observer=observer)
        self.assertEqual(received,[(0,0.,False),(1,.02,False),(2,.04,False),(3,.06,False)])
        self.assertFalse(np.any(result))
