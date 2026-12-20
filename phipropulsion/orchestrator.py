"""Bound a serial numerical queue and resume only whole, verified members."""
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import shutil
import tempfile

from .drive import simulate,KINDS
from .field_storage import pack,unpack
from .ledger import verify_receipt


def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def code_digest():
    paths=sorted(Path(__file__).parent.glob("*.py"))
    return sha(canonical({p.name:sha(p.read_bytes()) for p in paths}))


def require(work):
    if type(work) is not dict or set(work)!={"n","kind","seed","mode"}:
        raise ValueError("Unexpected or missing scalar queue fields")
    n,k,s,m=(work[x] for x in ("n","kind","seed","mode"))
    if type(n) is not int or not 16<=n<=64 or type(s) is not int or not 0<=s<2**32:
        raise ValueError("Pilot budget or seed exceeded")
    if k not in KINDS or m not in ("fixed","matched_work"): raise ValueError("Unrecognized scoped member")


def sealed(path, expected):
    path=Path(path)
    if path.is_symlink() or path.stat().st_size>2_000_000: raise ValueError("Unsafe receipt")
    data=json.loads(path.read_bytes())
    body=data.get("payload")
    if type(body) is not dict or sha(canonical(body))!=data.get("sha256") or body["identity"]!=expected:
        raise ValueError("Stale or modified receipt")
    for name in ("field.npz","ledger.json","sensor.json"):
        artifact=path.parent/name
        if artifact.is_symlink() or artifact.stat().st_size>3_000_000:
            raise ValueError("Unsafe artifact")
        raw=artifact.read_bytes()
        if sha(raw)!=body["artifacts"][name]: raise ValueError("Artifact digest mismatch")
        if name=="field.npz": field=unpack(raw,body["artifacts"][name])
        if name=="ledger.json": ledger=json.loads(raw)
    received=ledger["receipt"]
    verified=verify_receipt(received,ledger["samples"],manifest=ledger["solver_manifest"],field=field)
    good=bool(verified and received["conservation_passed"] and body["source"]["accepted"])
    if (body["status"]!=("NUMERICAL_PILOT" if good else "INVALID_NUMERICS") or
        received["terms_J"]!=body["terms_J"] or body["eligible_for_geometry_comparison"] is not False):
        raise ValueError("Archived receipt does not match the independently recomputed result")
    return body


def run_queue(directory,jobs,*,cancel=None,disk_cap=16_000_000,ram_cap=64_000_000):
    if type(jobs) not in (list,tuple) or not 1<=len(jobs)<=4:
        raise ValueError("Maximum four serial members")
    if type(disk_cap) is not int or type(ram_cap) is not int or min(disk_cap,ram_cap)<=0:
        raise ValueError("Invalid budget")
    for j in jobs: require(j)
    import numpy
    cust=dict(schema="phipropulsion.queue.v1",code_sha256=code_digest(),
              backend="numpy_float64_cpu",numpy=numpy.__version__,python=platform.python_version())
    if len(jobs)*3_000_000>disk_cap or max(j["n"] for j in jobs)**2*8*24>ram_cap:
        raise ValueError("Budget estimate exceeded")
    root=Path(directory)
    if root.is_symlink(): raise ValueError("Refusing symlink work directory")
    root.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(root).free < min(disk_cap,len(jobs)*3_000_000):
        raise ValueError("Insufficient filesystem space")
    lock=root/".queue-lock"
    lock.mkdir()
    receipts=[]
    try:
        for job in jobs:
            if cancel and cancel(): return {"state":"cancelled_between_members", "receipts":receipts}
            identity=sha(canonical({"configuration":job,**cust}))
            member=root/identity
            if member.is_symlink(): raise ValueError("Unsafe identity directory")
            if member.exists():
                receipts.append(sealed(member/"receipt.json",identity));continue
            result=simulate(**job,capture_frames=True)
            receipt=result["receipt"]
            verified=verify_receipt(receipt,result["samples"],manifest=result["manifest"],field=result["field"])
            good=bool(verified and receipt["conservation_passed"] and result["source"]["accepted"])
            raw,field_hash=pack(result["field"])
            ledger=canonical({"receipt":receipt,"samples":result["samples"],"solver_manifest":result["manifest"]})
            sensor=canonical({key:result[key] for key in ("sensor_m","drive_density_N_m2","time_s","frames")})
            if len(ledger)>3_000_000: raise ValueError("Run over archive limit")
            body=dict(identity=identity,configuration=job,custody=cust,
                      status="NUMERICAL_PILOT" if good else "INVALID_NUMERICS",
                      eligible_for_geometry_comparison=False,terms_J=receipt["terms_J"],
                      source=result["source"],artifacts={"field.npz":field_hash,"ledger.json":sha(ledger),"sensor.json":sha(sensor)})
            with tempfile.TemporaryDirectory(prefix=".pending-",dir=root) as pending:
                tmp=Path(pending)/"sealed"
                tmp.mkdir()
                (tmp/"field.npz").write_bytes(raw)
                (tmp/"ledger.json").write_bytes(ledger)
                (tmp/"sensor.json").write_bytes(sensor)
                (tmp/"receipt.json").write_bytes(canonical({"payload":body,"sha256":sha(canonical(body))}))
                os.rename(tmp,member)
            receipts.append(sealed(member/"receipt.json",identity))
        return {"state":"complete","receipts":receipts}
    finally:
        lock.rmdir()
