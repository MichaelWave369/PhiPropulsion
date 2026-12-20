"""Discrete conservation witnesses for the fixed scalar membrane."""
import hashlib
import json
import math

import numpy as np

from .solver import _integrate, _square, make_operator

TOLERANCE = 1e-3
FLOOR_J = 1e-14
SCHEMA = "phipropulsion.scalar-energy.v1"
KEYS = {"step", "E_start", "E_end", "W", "D_medium", "D_receiver", "D_sponge", "Q_out"}


def _digest(value):
    data = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def field_digest(array):
    """Grid shape and canonical row-major little-endian float64 bytes."""
    a = np.asarray(array, dtype="<f8", order="C")
    if not np.all(np.isfinite(a)):
        raise ValueError("cannot digest a nonfinite field")
    h = hashlib.sha256(str(a.shape).encode("ascii") + b":")
    h.update(a.tobytes())
    return h.hexdigest()


def _bilinear_faces(op, a, b):
    """Separate face-pair recursion, no use of solver A.apply output."""
    x = np.sum(op.x * np.diff(a, axis=0) * np.diff(b, axis=0), dtype=np.float64)
    y = np.sum(op.y * np.diff(a, axis=1) * np.diff(b, axis=1), dtype=np.float64)
    w = np.sum(op.wall*a*b, dtype=np.float64)
    return float(x + y + w)


def _sample_terms(rows):
    if type(rows) not in (list, tuple) or not 1 <= len(rows) <= 100_000:
        raise ValueError("no complete step ledger")
    cumulative, running = 0.0, 0.0
    start = rows[0]["E_start"]
    for i, row in enumerate(rows):
        if (type(row) is not dict or set(row) != KEYS or type(row["step"]) is not int
                or row["step"] != i or not all(type(v) in (int, float) and math.isfinite(v)
                                               for k, v in row.items() if k != "step")
                or row["Q_out"] != 0 or any(row[k] < 0 for k in ("D_medium","D_receiver","D_sponge"))):
            raise ValueError("invalid closed-boundary step row")
        if i and row["E_start"] != rows[i-1]["E_end"]:
            raise ValueError("discontinuous energy ledger")
        running += math.fsum((row["W"], -row["D_medium"], -row["D_receiver"], -row["D_sponge"], -row["Q_out"]))
        cumulative = max(cumulative, abs(row["E_end"] - start - running))
    terms = {"E_start":start, "E_end":rows[-1]["E_end"],
             "W_plus":math.fsum(max(0,r["W"]) for r in rows),
             "W_minus":math.fsum(max(0,-r["W"]) for r in rows),
             **{k:math.fsum(r[k] for r in rows) for k in ("D_medium","D_receiver","D_sponge","Q_out")}}
    residual = math.fsum((terms["E_end"],-terms["E_start"],-terms["W_plus"],terms["W_minus"],
                         terms["D_medium"],terms["D_receiver"],terms["D_sponge"],terms["Q_out"]))
    maximum = max(cumulative, abs(residual))
    norm = max(abs(start), terms["W_plus"]+terms["W_minus"], FLOOR_J)
    relative = maximum / norm
    if not all(math.isfinite(v) for v in (residual, maximum, norm, relative)):
        raise ValueError("nonfinite aggregate")
    return {"terms_J":terms, "residual_J":residual, "max_abs_residual_J":maximum,
            "normalization_J":norm, "normalization_mode":"absolute_floor" if norm == FLOOR_J else "relative",
            "relative_residual":relative, "tolerance_fraction":TOLERANCE,
            "conservation_passed":relative <= TOLERANCE}


def run_ledger(n, steps, dt, *, mass=1.0, stiffness=1.0, damping=0.0, boundary="dirichlet",
               initial=None, velocity=None, force=None, observer=None, receiver_damping=0.0,
               sponge_damping=0.0):
    """damping is total; receiver and sponge are non-overlapping component masks."""
    op = make_operator(n, mass, stiffness, damping, boundary)
    rec = _square(receiver_damping, n, "receiver damping", nonnegative=True)*op.h**2
    sponge = _square(sponge_damping, n, "sponge damping", nonnegative=True)*op.h**2
    medium = op.damping-rec-sponge
    if np.any(medium < 0) or np.any((rec > 0) & (sponge > 0)):
        raise ValueError("invalid damping partition")
    samples = []
    forcing = hashlib.sha256()

    def record(k, p, u, v, f):
        vm, vp = (u-p)/dt, (v-u)/dt
        vv = (vm+vp)/2
        sq = vv*vv
        e0 = .5*(float(np.sum(op.mass*vm*vm))+_bilinear_faces(op, p, u))
        e1 = .5*(float(np.sum(op.mass*vp*vp))+_bilinear_faces(op, u, v))
        row = {"step":k, "E_start":e0, "E_end":e1, "W":float(dt*np.sum(f*vv)),
               "D_medium":float(dt*np.sum(medium*sq)), "D_receiver":float(dt*np.sum(rec*sq)),
               "D_sponge":float(dt*np.sum(sponge*sq)), "Q_out":0.0}
        if not all(math.isfinite(x) for x in row.values()):
            raise FloatingPointError("nonfinite energy record")
        forcing.update(np.asarray(f,dtype="<f8",order="C").tobytes())
        samples.append(row)

    field = _integrate(op, steps, dt, initial, velocity, force, observer, record)
    manifest = {"n":n,"steps":steps,"dt":float(dt),"boundary":boundary,
                "mass":field_digest(op.mass),"stiffness_x":field_digest(op.x),
                "stiffness_y":field_digest(op.y),"wall":field_digest(op.wall),
                "damping_total":field_digest(op.damping),"damping_receiver":field_digest(rec),
                "damping_sponge":field_digest(sponge),"forcing":forcing.hexdigest(),
                "initial":field_digest(_square(0.0 if initial is None else initial,n,"initial")),
                "velocity":field_digest(_square(0.0 if velocity is None else velocity,n,"velocity"))}
    receipt = {"schema":SCHEMA,"manifest_sha256":_digest(manifest),
               "field_sha256":field_digest(field),"samples_sha256":_digest(samples),
               "unit":"J", **_sample_terms(samples)}
    return {"field":field, "receipt":{**receipt,"receipt_sha256":_digest(receipt)},
            "samples":tuple(samples),"manifest":manifest}


def verify_receipt(receipt, samples, *, manifest=None, field=None):
    """Verify inner integrity and independently recalculate closure from recorded rows.

    Supplying an independently retained manifest and field verifies those bindings too.
    This is not an authenticity check or a substitute for reproduction.
    """
    try:
        proof = dict(receipt)
        witness = proof.pop("receipt_sha256")
        binding = {"schema","manifest_sha256","field_sha256","samples_sha256","unit"}
        computed = _sample_terms(samples)
        if set(proof) != binding | computed.keys():
            return False
        if type(proof["conservation_passed"]) is not bool:
            return False
        if any(type(proof[k]) is not str or len(proof[k]) != 64 or
               any(c not in "0123456789abcdef" for c in proof[k])
               for k in ("manifest_sha256","field_sha256","samples_sha256")):
            return False
        return (witness == _digest(proof) and proof["schema"] == SCHEMA and proof["unit"] == "J"
                and proof["samples_sha256"] == _digest(samples)
                and (manifest is None or (manifest["steps"] == len(samples)
                                          and proof["manifest_sha256"] == _digest(manifest)))
                and (field is None or proof["field_sha256"] == field_digest(field))
                and all(proof[k] == v for k, v in computed.items())
                and computed["conservation_passed"])
    except (ValueError, TypeError, KeyError, OverflowError):
        return False
