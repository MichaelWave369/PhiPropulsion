"""Versioned local mock contracts. No transport, commands or operational authority."""
from .orchestrator import sha,canonical

SCHEMA="phipropulsion.adapter.v1"
PROFILES={"PhiGenesis":"formation","Fibfinity369":"scaling","Altermath":"representation",
          "PhiField":"field","PhiLemma":"verification","PhiInfinitum":"hypothesis"}


def request(payload,expected_sha256):
    if type(payload) is not dict or set(payload)!={"schema","target","operation","digest","mode"}:
        raise ValueError("Unknown adapter shape")
    digest=payload["digest"]
    target=payload["target"]
    if (type(target) is not str or target not in PROFILES or payload["schema"]!=SCHEMA or
            payload["operation"]!=PROFILES[target] or payload["mode"] not in ("MOCK","LIVE")
            or type(digest) is not str or len(digest)!=64 or any(c not in "0123456789abcdef" for c in digest)):
        raise ValueError("Incompatible scope, schema or artifact")
    if expected_sha256!=sha(canonical(payload)): raise ValueError("Caller digest disagrees")
    return {"schema":SCHEMA,"target":target,"request_sha256":expected_sha256,"authority":"none",
            "status":"MOCK" if payload["mode"]=="MOCK" else "UNAVAILABLE","remote_response_observed":False}
