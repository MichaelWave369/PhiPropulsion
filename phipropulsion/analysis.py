"""R06: reproducible, scalar-wave-only comparison and spectral analysis.

A computed number is not a verified numerical result. Callers must supply
conservation and resolution dispositions before comparison. No file/network I/O.
"""
from collections.abc import Mapping
from hashlib import sha256
from math import isfinite
from numbers import Real
import json
import re

import numpy as np

INELIGIBLE = frozenset({
    "INVALID_NUMERICS", "UNRESOLVED_RESOLUTION", "UNRESOLVED", "INVALID",
    "DEFERRED", "ALIAS", "NOT_EXECUTED",
})
SCHEMA = "phipropulsion.r06.protocol.v1"
VARIANTS = tuple(f"{letter}{n}" for letter in "ABCDEFGHI" for n in range(1, 4))
_PAIR = re.compile(r"[a-zA-Z0-9._:-]{1,128}")


class AnalysisError(ValueError):
    pass


def _number(value):
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, Real):
        raise AnalysisError("Expected finite real number")
    try:
        number = float(value)
    except (ValueError, OverflowError) as exc:
        raise AnalysisError("Expected finite real number") from exc
    if not isfinite(number):
        raise AnalysisError("Expected finite real number")
    return number


def _trace(values):
    try:
        a = np.asarray(values)
    except (TypeError, ValueError, OverflowError) as exc:
        raise AnalysisError("Expected a bounded one-dimensional numeric trace") from exc
    if a.ndim != 1 or not 8 <= len(a) <= 262144 or a.dtype.kind not in "fiu":
        raise AnalysisError("Expected a bounded one-dimensional numeric trace")
    a = a.astype(np.float64, copy=False)
    if not np.isfinite(a).all() or (np.abs(a) > 1e140).any():
        raise AnalysisError("Nonfinite or excessive trace")
    return a


def _band(band, nyquist):
    if band is None:
        return 0.0, nyquist
    if not isinstance(band, (list, tuple)) or len(band) != 2:
        raise AnalysisError("Expected a frequency interval in Hz")
    lo, hi = (_number(x) for x in band)
    if not 0 <= lo < hi <= nyquist:
        raise AnalysisError("Frequency band must lie within Nyquist")
    return lo, hi


def spectrum(samples, dt, drive=None, band=None):
    """Hann-windowed one-sided amplitudes; optional complex transfer analysis.

    Time sampling must be uniform; no padding or peak interpolation conceals
    the actual bin spacing. Q is reported only when both half-power crossings
    are bracketed inside the requested band and span at least two FFT bins.
    """
    dt = _number(dt)
    if not 1e-12 <= dt <= 1e9:
        raise AnalysisError("Sample interval outside spectral budget")
    y = _trace(samples)
    n = len(y)
    hz = np.fft.rfftfreq(n, d=dt)
    df = 1.0 / (n * dt)
    band_info = _band(band, 0.5 / dt)
    lo, hi = band_info
    window = np.hanning(n)
    fundamental = np.fft.rfft((y - y.mean()) * window)
    amplitude = np.abs(fundamental) * (2.0 / window.sum())
    amplitude[0] *= 0.5
    if n % 2 == 0:
        amplitude[-1] *= 0.5
    mag = phase = None
    floor = None
    metric = amplitude
    if drive is not None:
        x = _trace(drive)
        if len(x) != n:
            raise AnalysisError("Drive and response must share window and cadence")
        f_force = np.fft.rfft((x - x.mean()) * window)
        input_magnitude = np.abs(f_force)
        floor = max(1e-150, float(input_magnitude.max()) * 1e-8)
        directed = input_magnitude >= floor
        ratio = np.zeros(len(hz), dtype=np.complex128)
        ratio[directed] = fundamental[directed] / f_force[directed]
        metric = np.where(directed, np.abs(ratio), np.nan)
        mag = [float(v) if valid else None for v, valid in zip(metric, directed)]
        phase = [float(v) if valid else None for v, valid in zip(np.angle(ratio), directed)]
    mask = (lo <= hz) & (hz <= hi) & np.isfinite(metric)
    mask[0] = False  # mean removed
    eligible = np.flatnonzero(mask)
    peak = None
    status = "NO_RESOLVABLE_PEAK"
    if len(eligible):
        p = int(eligible[np.argmax(metric[eligible])])
        # Edge bins, ties and zeros do not constitute a resolved local peak.
        if (0 < p < len(hz) - 1 and mask[p - 1] and mask[p + 1]
                and metric[p] > max(metric[p - 1], metric[p + 1], 0.0)):
            peak = {"frequency_hz": float(hz[p]), "bin_halfwidth_hz": 0.5 * df,
                    "value": float(metric[p]), "bandwidth_hz": None, "q": None}
            status = "PEAK_BIN_ONLY"
            threshold = metric[p] / np.sqrt(2.0)
            left = p - 1
            while left >= 0 and mask[left] and metric[left] > threshold:
                left -= 1
            right = p + 1
            while right < len(hz) and mask[right] and metric[right] > threshold:
                right += 1
            if left >= 0 and right < len(hz) and mask[left] and mask[right]:
                def crossing(a, b):
                    return hz[a] + (hz[b] - hz[a]) * (threshold - metric[a]) / (metric[b] - metric[a])
                width = float(crossing(right - 1, right) - crossing(left, left + 1))
                if width >= 2 * df:
                    peak.update(bandwidth_hz=width, q=float(hz[p]) / width)
                    status = "BANDWIDTH_RESOLVED"
    return {"classification": "SCALAR_SPECTRAL_ESTIMATE", "frequencies_hz": hz.tolist(),
            "response_amplitudes": amplitude.tolist(), "transfer_magnitude": mag,
            "transfer_phase_rad": phase, "drive_fft_support_floor": floor,
            "band_hz": list(band_info), "peak": peak, "peak_status": status,
            "sample_count": n, "window_duration_s": n * dt, "window": "hann",
            "detrend": "subtract_mean", "bin_resolution_hz": df, "nyquist_hz": 0.5 / dt,
            "peak_basis": "response_amplitude" if drive is None else "transfer_magnitude"}


def load_fraction(d_receiver, w_plus):
    """Actual modeled receiver dissipation / positive input. Not thrust."""
    d, w = _number(d_receiver), _number(w_plus)
    if d < 0 or w <= 0:
        raise AnalysisError("Receiver loss must be nonnegative and positive work nonzero")
    fraction = d / w
    if not isfinite(fraction):
        raise AnalysisError("Nonfinite work-normalized metric")
    return fraction


def _decision(lo, hi, margin):
    if -margin < lo and hi < margin:
        return "VALID_EQUIVALENT"
    if lo > margin:
        return "VALID_ADVANTAGE"
    if hi < margin:
        return "VALID_NO_ADVANTAGE"
    return "VALID_INCONCLUSIVE"


def paired_effect(rows, *, margin, confidence=.95, seed=0, draws=4000, stochastic=True,
                  protocol=None, protocol_digest=None):
    """Compare independent matched evaluation pairs; no train/invalid/alias rows.

    Valid stochastic rows are independent sampling units (caller-audited).
    Valid deterministic rows require a nonnegative systematic numerical bound
    on each difference. Their envelope is not a confidence interval or p-value.
    """
    margin, confidence = _number(margin), _number(confidence)
    if not 0 < margin <= 1 or not 0.5 < confidence < 1 or type(stochastic) is not bool:
        raise AnalysisError("Unapproved margin, confidence or sampling design")
    if type(seed) is not int or not 0 <= seed < 2**32 or type(draws) is not int or not 100 <= draws <= 10000:
        raise AnalysisError("Outside bootstrap resource budget")
    if not isinstance(rows, (list, tuple)) or len(rows) > 512:
        raise AnalysisError("Expected at most 512 pre-matched rows")
    if (protocol is None) != (protocol_digest is None):
        raise AnalysisError("Provide both protocol and its frozen digest")
    if protocol is not None and (not verify_protocol(protocol, protocol_digest) or
                                 margin != protocol["margin"] or len(rows) > protocol["max_runs"]):
        raise AnalysisError("Comparison does not match the frozen protocol")
    seen, used_seeds, excluded, differences, uncertainty = set(), set(), [], [], []
    if not all(isinstance(row, Mapping) and type(row.get("pair_id")) is str for row in rows):
        raise AnalysisError("Expected matched-run records with IDs")
    for row in sorted(rows, key=lambda row: row["pair_id"]):
        pid, status, split = row.get("pair_id"), row.get("status"), row.get("split")
        if type(pid) is not str or not _PAIR.fullmatch(pid) or pid in seen:
            raise AnalysisError("Missing or duplicate pair ID")
        seen.add(pid)
        if not isinstance(status, str) or status not in INELIGIBLE | {"VALID"}:
            raise AnalysisError("Missing or unknown validity disposition")
        if split not in ("train", "evaluation", "holdout"):
            raise AnalysisError("Missing or unknown data partition")
        if protocol is not None:
            replicate = row.get("replicate_seed")
            own_split = protocol["train_seeds" if split == "train" else "holdout_seeds"]
            if type(replicate) is not int or replicate not in own_split:
                raise AnalysisError("Replicate seed is outside its frozen partition")
            if stochastic and split != "train" and status == "VALID":
                if replicate in used_seeds:
                    raise AnalysisError("Repeated valid replicate is not independent")
                used_seeds.add(replicate)
        if split == "train" or status != "VALID":
            excluded.append({"pair_id": pid, "status": status, "split": split})
            continue
        d = _number(row.get("candidate")) - _number(row.get("baseline"))
        if not isfinite(d) or abs(d) > 1e100:
            raise AnalysisError("Excessive paired difference")
        differences.append(d)
        if not stochastic:
            bound = _number(row.get("numerical_uncertainty_bound"))
            if not 0 <= bound <= 1e100:
                raise AnalysisError("Missing or invalid systematic numerical bound")
            uncertainty.append(bound)
    n = len(differences)
    summary = {"included": n, "excluded": excluded, "margin": margin,
               "mean_effect": None, "interval": None, "protocol_sha256": protocol_digest,
               "classification": "NOT_EXECUTED"}
    if not n:
        return summary
    summary["mean_effect"] = float(np.mean(differences))
    if stochastic:
        if n < 2:
            return {**summary, "classification": "VALID_INCONCLUSIVE", "reason": "Fewer than two independent pairs"}
        rng = np.random.Generator(np.random.PCG64(seed))
        # Chunk selection to a bounded working set regardless of accepted n.
        d = np.asarray(differences, dtype=np.float64)
        means = np.concatenate([d[rng.integers(0, n, size=(min(128, draws - off), n))].mean(axis=1)
                                for off in range(0, draws, 128)])
        alpha = (1.0 - confidence) / 2
        lo, hi = (float(v) for v in np.quantile(means, [alpha, 1-alpha]))
        method = {"method": "paired_percentile_bootstrap", "confidence": confidence,
                  "draws": draws, "seed": seed}
    else:
        lo = min(d - u for d, u in zip(differences, uncertainty))
        hi = max(d + u for d, u in zip(differences, uncertainty))
        method = {"method": "systematic_envelope_no_sampling_interval"}
    return {**summary, **method, "interval": [lo, hi], "classification": _decision(lo, hi, margin)}


def holm(p_values):
    """Holm familywise adjustment over a preregistered family of p-values."""
    if not isinstance(p_values, Mapping) or len(p_values) > 64:
        raise AnalysisError("Expected a bounded test family")
    if any(type(k) is not str or not _PAIR.fullmatch(k) for k in p_values):
        raise AnalysisError("Invalid hypothesis name")
    p = {key: _number(value) for key, value in p_values.items()}
    if any(not 0.0 <= value <= 1.0 for value in p.values()):
        raise AnalysisError("p-value outside [0,1]")
    out = {}
    prev = 0.0
    for rank, key in enumerate(sorted(p, key=lambda k: (p[k], k))):
        prev = min(1.0, max(prev, (len(p) - rank) * p[key]))
        out[key] = prev
    return out


def verify_protocol(payload, expected_sha256):
    return type(expected_sha256) is str and freeze_protocol(payload) == expected_sha256


def freeze_protocol(payload):
    """Digest locked scalar smoke protocol; not proof that it was executed."""
    required = {"schema", "campaign", "kind", "primary_metric", "band_hz", "controls",
                "geometry_ids", "train_seeds", "holdout_seeds", "margin", "max_runs",
                "minimum_cells_per_feature", "minimum_cells_per_wavelength", "plot_labels"}
    if type(payload) is not dict or set(payload) != required:
        raise AnalysisError("Missing or unexpected preregistration fields")
    if (payload["schema"], payload["campaign"], payload["kind"], payload["primary_metric"]) != (
            SCHEMA, "PhiP001", "smoke_nonconfirmatory", "D_receiver/W_plus"):
        raise AnalysisError("Unsupported protocol")
    _band(payload["band_hz"], 20)
    control, geom = payload["controls"], payload["geometry_ids"]
    if (type(geom) is not list or tuple(geom) != VARIANTS or
            control != ["A1", "I1", "I2"]):
        raise AnalysisError("Missing full disposition inventory or declared baseline controls")
    train, test = payload["train_seeds"], payload["holdout_seeds"]
    for seeds in (train, test):
        if (type(seeds) is not list or not 1 <= len(seeds) <= 32 or
                any(type(seed) is not int or not 0 <= seed < 2**32 for seed in seeds) or
                len(set(seeds)) != len(seeds)):
            raise AnalysisError("Invalid seed partition")
    if set(train) & set(test):
        raise AnalysisError("Train seeds overlap holdout")
    if not 0 < _number(payload["margin"]) <= 1:
        raise AnalysisError("Invalid absolute practical margin")
    if (type(payload["max_runs"]) is not int or not 1 <= payload["max_runs"] <= 128
            or type(payload["minimum_cells_per_feature"]) is not int
            or not 6 <= payload["minimum_cells_per_feature"] <= 32
            or type(payload["minimum_cells_per_wavelength"]) is not int
            or not 20 <= payload["minimum_cells_per_wavelength"] <= 64):
        raise AnalysisError("Unsafe resource or resolution limit")
    if payload["plot_labels"] != ["Hz", "scalar amplitude (m)", "receiver loss / positive input"]:
        raise AnalysisError("Plot units are not the reference conventions")
    return sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False,
                             ensure_ascii=False).encode("utf-8")).hexdigest()

def spectrum_svg(result):
    """Bounded static display of computed response bins (never interpolated data)."""
    if not isinstance(result, Mapping) or result.get("classification") != "SCALAR_SPECTRAL_ESTIMATE":
        raise AnalysisError("Expected a scalar spectrum result")
    f = result.get("frequencies_hz")
    a = result.get("response_amplitudes")
    if (not isinstance(f, list) or not isinstance(a, list) or not 5 <= len(f) <= 131073
            or len(a) != len(f)):
        raise AnalysisError("Malformed spectral axes")
    f, a = [_number(x) for x in f], [_number(x) for x in a]
    if f[0] != 0 or f[-1] <= 0 or any(x < 0 for x in a) or any(x >= y for x, y in zip(f, f[1:])):
        raise AnalysisError("Malformed spectral units")
    step = max(1, (len(a) + 1023) // 1024)
    positions = list(range(0, len(a), step))
    if positions[-1] != len(a)-1:
        positions.append(len(a)-1)
    ceiling = max(a) or 1.0
    points = " ".join(f"{44+572*(f[i]/f[-1]):.3f},{293-245*(a[i]/ceiling):.3f}" for i in positions)
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 336" role="img" '
            'aria-label="Computed scalar spectrum"><title>Computed scalar spectrum</title>'
            '<desc>Display of sampled bins; long spectra are decimated.</desc>'
            '<path d="M44 44V293H616" fill="none" stroke="currentColor"/>'
            f'<polyline points="{points}" fill="none" stroke="#14786d"/>'
            '<text x="44" y="26" fill="currentColor">Scalar amplitude (m)</text>'
            f'<text x="44" y="318" fill="currentColor">0 to {f[-1]:.6g} Hz · display step {step} bin(s)</text></svg>')
