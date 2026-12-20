"""Reproducible bounded verification pilot, not a confirmatory geometry ranking."""
import json
from pathlib import Path

from .analysis import spectrum
from .field_storage import unpack
from .geometry import dispositions,generate
from .orchestrator import canonical,sha,run_queue
from .refinement import sweep


def preview(directory):
    root=Path(directory)
    # Bound before geometry work: this is a registry preseason with one homogeneous pilot.
    jobs=[dict(n=32,kind="pulse",seed=0,mode="matched_work")]
    queue=run_queue(root,jobs)
    receipt=queue["receipts"][0]
    # Geometry resolutions are pilot-only; lower bounds reflect physical features, never visual size alone.
    inventory=dispositions(64,shortest_wavelength=0.1)
    entries=[]
    for one in inventory:
        ident=one.get("id",one.get("variant"))
        if not ident:
            raise ValueError("Geometry inventory lacks identity")
        manifest=generate(ident)
        state=one.get("status",manifest["status"])
        if state not in ("DEFERRED","ALIAS") and not state.startswith(("UNRESOLVED","INVALID")):
            state="NOT_EXECUTED"
        entries.append(dict(run_id=f"geometry:{ident}",status=state,
                            geometry=dict(id=ident,centers=[[p["x"],p["y"]] for p in manifest["primitives"]],reason="Primitive centers only; no comparative field was computed."),
                            field=None,spectra=None,energy=None,comparison=None))
    if len(entries)!=27: raise ValueError("Incomplete declared inventory")

    directory=root/receipt["identity"]
    field=unpack((directory/"field.npz").read_bytes(),receipt["artifacts"]["field.npz"])
    sensor=json.loads((directory/"sensor.json").read_bytes())
    spec=spectrum(sensor["sensor_m"],receipt["source"]["dt_s"])
    # Retain the original spectral units and finite display arrays. Spectrum API exposes JSON values.
    hz=spec.get("frequency_hz",spec.get("frequencies_hz"))
    mag=spec.get("magnitude",spec.get("response_amplitudes"))
    if hz is None or mag is None:
        raise ValueError("Spectrum result incompatible with preview contract")
    terms={**receipt["terms_J"],"source":receipt["source"]["classification"]}
    pilot=dict(run_id=receipt["identity"],status=("VALID_INCONCLUSIVE" if receipt["status"]=="NUMERICAL_PILOT"
                 else "INVALID_NUMERICS"),geometry=dict(id="homogeneous-reference",centers=[],
                 reason="Standalone numerical pilot, not a 27-variant comparison."),
                 field=dict(unit="m",width=int(field.shape[1]),height=int(field.shape[0]),values=field.ravel().tolist(),frames=sensor["frames"]),
                 spectra=dict(frequency_hz=list(hz),magnitude=list(mag)),
                 energy=terms,comparison=dict(eligible=False,reason="No resolved matched geometry comparison."))
    inner=dict(schema="phipropulsion.preview.v1",runs=[pilot,*entries])
    raw=canonical(inner)
    wire=dict(encoding="utf-8",payload=raw.decode("utf-8"),sha256=sha(raw))
    return wire,{"pilot":receipt,"geometry_dispositions":inventory,"confirmatory_comparisons":0,
                 "classification":"bounded_numerical_pilot","benchmark":sweep((16,32,64)),
                 "maxwell":"deferred"}
