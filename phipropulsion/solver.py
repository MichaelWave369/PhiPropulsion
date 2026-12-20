"""Matrix-free conservative cell-centred scalar membrane, SI, CPU float64."""
from dataclasses import dataclass
from numbers import Real

import numpy as np


def _square(value, n, name, *, positive=False, nonnegative=False):
    raw = np.asarray(value)
    if raw.dtype.kind not in "iuf" or raw.shape not in ((), (n, n)):
        raise ValueError(f"{name} must be a real scalar or an n by n square")
    array = np.full((n, n), raw, dtype=np.float64) if raw.ndim == 0 else np.array(raw, dtype=np.float64, copy=True)
    if (not np.all(np.isfinite(array)) or (positive and np.any(array <= 0))
            or (nonnegative and np.any(array < 0))):
        raise ValueError(f"{name} outside the finite admissible range")
    return array


def _harmonic(a, b):
    lo, hi = np.minimum(a, b), np.maximum(a, b)
    return lo * (2.0 / (1.0 + lo / hi))


@dataclass(frozen=True)
class Operator:
    """Face coefficients for A, and diagonal M/B including cell area."""
    n: int
    h: float
    mass: np.ndarray
    damping: np.ndarray
    x: np.ndarray
    y: np.ndarray
    wall: np.ndarray
    bound: float

    def apply(self, u):
        """A u; interior faces contribute equal and opposite fluxes."""
        out = self.wall * u
        fx = self.x * (u[1:, :] - u[:-1, :])
        fy = self.y * (u[:, 1:] - u[:, :-1])
        out[:-1, :] -= fx
        out[1:, :] += fx
        out[:, :-1] -= fy
        out[:, 1:] += fy
        return out


def make_operator(n, mass=1.0, stiffness=1.0, damping=0.0, boundary="dirichlet"):
    if type(n) is not int or not 2 <= n <= 1024:
        raise ValueError("n must be an integer in [2,1024]")
    if boundary not in ("dirichlet", "neumann"):
        raise ValueError("unsupported boundary")
    h = 1.0 / n
    m = _square(mass, n, "mass", positive=True) * h**2
    b = _square(damping, n, "damping", nonnegative=True) * h**2
    k = _square(stiffness, n, "stiffness", positive=True)
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        x = _harmonic(k[1:, :], k[:-1, :])
        y = _harmonic(k[:, 1:], k[:, :-1])
        wall = np.zeros((n, n), dtype=np.float64)
        if boundary == "dirichlet":
            wall[0, :] += 2 * k[0, :]
            wall[-1, :] += 2 * k[-1, :]
            wall[:, 0] += 2 * k[:, 0]
            wall[:, -1] += 2 * k[:, -1]
        rows = wall.copy()
        rows[:-1, :] += 2 * x
        rows[1:, :] += 2 * x
        rows[:, :-1] += 2 * y
        rows[:, 1:] += 2 * y
        bound = float(np.max(rows / m))
    if not np.isfinite(bound) or bound <= 0 or np.any(m <= 0):
        raise ValueError("unrepresentable spectral bound")
    return Operator(n, h, m, b, x, y, wall, bound)


def _view(u):
    snap = u.copy()
    snap.flags.writeable = False
    return snap


def _integrate(op, steps, dt, initial, velocity, force, observer, step_record=None):
    if type(steps) is not int or not 1 <= steps <= 100_000:
        raise ValueError("steps must be an integer in [1,100000]")
    if (isinstance(dt, (bool, np.bool_)) or not isinstance(dt, Real) or not np.isfinite(dt) or dt <= 0
            or dt >= 2.0 / np.sqrt(op.bound) or dt*dt == 0):
        raise ValueError("unsafe or unrepresentable timestep (certified CFL)")
    if op.n * op.n * steps > 2**30:
        raise ValueError("cell-step budget exceeded")
    if force is not None and not callable(force):
        raise ValueError("force must be a callable of time")
    if observer is not None and not callable(observer):
        raise ValueError("observer must be callable")
    n = op.n
    u = _square(0.0 if initial is None else initial, n, "initial")
    v = _square(0.0 if velocity is None else velocity, n, "velocity")
    f0 = np.zeros_like(u) if force is None else _square(force(0.0), n, "force") * op.h**2
    if observer is not None:
        observer(0, 0.0, _view(u))
    with np.errstate(over="ignore",invalid="ignore",divide="ignore"):
        a = (f0 - op.damping * v - op.apply(u)) / op.mass
        prev = u - dt*v + (0.5*dt**2)*a
        nxt = u + dt*v + (0.5*dt**2)*a
        denominator = op.mass + 0.5*dt*op.damping
        if (not np.all(np.isfinite(prev)) or not np.all(np.isfinite(nxt))
                or not np.all(np.isfinite(denominator))):
            raise FloatingPointError("nonfinite startup")
        if step_record is not None:
            step_record(0, prev, u, nxt, f0)
        prev, u = u, nxt
        if observer is not None:
            observer(1, dt, _view(u))
        for k in range(1, steps):
            f = f0 if force is None else _square(force(k*dt), n, "force") * op.h**2
            nxt = u + (op.mass*(u-prev) - 0.5*dt*op.damping*(u-prev)
                       + dt**2*(f-op.apply(u))) / denominator
            if not np.all(np.isfinite(nxt)):
                raise FloatingPointError(f"nonfinite field at step {k+1}")
            if step_record is not None:
                step_record(k, prev, u, nxt, f)
            prev, u = u, nxt
            if observer is not None:
                observer(k+1, (k+1)*dt, _view(u))
    return u


def solve(n, steps, dt, *, mass=1.0, stiffness=1.0, damping=0.0,
          boundary="dirichlet", initial=None, velocity=None, force=None, observer=None):
    """Advance a 1 m square. Values: displacement m, density kg/m², stiffness N/m,
    damping kg/(m² s), velocity m/s and force density N/m². Time in seconds.
    Observer receives isolated, read-only snapshots at all grid times incl. t=0.
    """
    op = make_operator(n, mass, stiffness, damping, boundary)
    return _integrate(op, steps, dt, initial, velocity, force, observer)
