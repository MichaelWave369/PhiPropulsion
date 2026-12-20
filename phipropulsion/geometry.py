"""Deterministic geometry candidates for a square scalar membrane, not an apparatus."""
import hashlib
import json
import math
from itertools import combinations
from types import MappingProxyType

import numpy as np

SCHEMA = "phipropulsion.geometry.v1"
NAMES = (
    ("square lattice", "uniform rings", "rectangular lattice"),
    ("Fibonacci radii", "interleaved Fibonacci increments", "Fibonacci ring allocation"),
    ("golden radial ratio", "alternating golden ratios", "golden-angle point spiral"),
    ("reciprocal Fibonacci radii", "reciprocal annuli", "reciprocal radius reversal"),
    ("coordinate search", "evolutionary search", "surrogate search"),
    ("uniform rejection", "Poisson-disk growth", "truncated Gaussian rejection"),
    ("nested disk clusters", "phased nested disk clusters", "self-similar clustered rings"),
    ("nested rotated squares", "tapered square point mesh", "recursive quadrant allocation"),
    ("rectangular obstacle", "tapered scalar guide", "straight scalar guide proxy"),
)
SEEDS = dict(zip("ABCDEFGHI", (42,1009,27369,8091,521,99999,343,76543,0)))
REGISTRY = MappingProxyType({f"{family}{i}":title for family,names in zip(SEEDS,NAMES)
                             for i,title in enumerate(names,1)})
RADIUS = 0.015
GAP = 0.005
COUNT = 24
EXTENT = 0.35
AREA = COUNT * math.pi * RADIUS**2
PHI = (1 + math.sqrt(5))/2


def _sha(value):
    raw=json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode("ascii")
    return hashlib.sha256(raw).hexdigest()


def _circle(radius, count, phase=0, x=0, y=0):
    return [(x+radius*math.cos(phase+2*math.pi*j/count),
             y+radius*math.sin(phase+2*math.pi*j/count)) for j in range(count)]


def _rings(radii, counts, phases=(0,0.2,0.4)):
    return [point for r,n,p in zip(radii,counts,phases) for point in _circle(r,n,p)]


def _lattice(dx,dy):
    points=[(dx*(i-2.5),dy*(j-1.5)) for i in range(6) for j in range(4)]
    return points


def _random_points(variant,rng):
    selected=[]
    for _ in range(10000):
        if variant=="F1":
            x,y=rng.uniform(-0.33,0.33,2)
        elif variant=="F2" and selected:
            px,py=selected[int(rng.integers(len(selected)))]
            angle=rng.uniform(0,2*math.pi)
            radius=rng.uniform(0.039,0.085)
            x,y=px+radius*math.cos(angle),py+radius*math.sin(angle)
        else:
            x,y=rng.normal(0,0.13,2)
        if math.hypot(x,y) <= 0.326 and all(math.hypot(x-a,y-b)>=2*RADIUS+GAP+0.0003 for a,b in selected):
            selected.append((float(x),float(y)))
        if len(selected)==COUNT:
            break
    return selected


def _square(r, angle):
    turns=[(-1,-1),(0,-1),(1,-1),(1,0),(1,1),(0,1),(-1,1),(-1,0)]
    return [(r*(x*math.cos(angle)-y*math.sin(angle)),
             r*(x*math.sin(angle)+y*math.cos(angle))) for x,y in turns]


def _parts(variant,rng):
    if variant=="D2":
        return [{"kind":"annulus","x":0.5,"y":0.5,"r":r,
                 "inner":math.sqrt(r*r-AREA/(4*math.pi))}
                for q in (8,5,3,2) for r in (0.070+(1/q-1/8)*(0.240/(1/2-1/8)),)]
    if variant[0]=="I":
        length={"I1":0.26,"I2":0.52,"I3":0.60}[variant]
        half=AREA/(2*length)
        ratio=0.58 if variant=="I2" else 0.0
        return [{"kind":"strip","x":0.5,"y":0.5,"length":length,
                 "left_half":half*(1+ratio),"right_half":half*(1-ratio)}]
    if variant=="A1": p=_lattice(0.091,0.091)
    elif variant=="A2": p=_rings((0.10,0.20,0.306),(6,8,10))
    elif variant=="A3": p=_lattice(0.101,0.061)
    elif variant=="B1": p=_rings(tuple(0.100*x for x in (1,2,3)),(6,8,10))
    elif variant=="B2": p=_rings((0.082,0.082+0.042*2,0.082+0.042*(2+3)),(5,8,11),(0.16,0.41,0.05))
    elif variant=="B3": p=_rings((0.102,0.206,0.309),(4,8,12))
    elif variant=="C1": p=_rings(tuple(0.315*PHI**(-k) for k in (2,1,0)),(6,8,10))
    elif variant=="C2": p=_rings((0.32/PHI**3,0.32/PHI**2,0.32),(6,8,10))
    elif variant=="C3": p=[(r*math.cos(a),r*math.sin(a))
                           for r,a in ((0.317*math.sqrt((j+0.5)/COUNT),2*math.pi*j/PHI**2)
                                       for j in range(COUNT))]
    elif variant in ("D1","D3"):
        p=_rings((0.075,0.13125,0.300),(5,7,12))
        if variant=="D3": p.reverse()
    elif variant[0]=="F": p=_random_points(variant,rng)
    elif variant=="G1":
        p=[q for x,y in _circle(0.205,4) for q in _circle(0.049,6,0.14,x,y)]
    elif variant=="G2":
        p=[q for j,(x,y) in enumerate(_circle(0.18,3)) for q in _circle(0.061,8,j*0.16,x,y)]
    elif variant=="G3":
        p=[q for j,(x,y) in enumerate(_circle(0.213,4,0.35))
           for q in _circle(0.047*1.12**(j%2),6,0.23*j,x,y)]
    elif variant=="H1": p=[q for r,t in ((0.054,0.13),(0.118,0.32),(0.220,0.09)) for q in _square(r,t)]
    elif variant=="H2": p=[(x,y+0.016*math.copysign(1,y)*abs(x)/0.22) for x,y in _lattice(0.087,0.079)]
    elif variant=="H3":
        quads=[(-1,-1),(-1,1),(1,-1),(1,1)]
        subtile=sorted(((i,j) for i in range(4) for j in range(3)),key=lambda xy:(sum(xy),xy))
        p=[(sx*(0.079+0.044*i),sy*(0.079+0.044*j))
           for (sx,sy),count in zip(quads,(3,4,7,10)) for i,j in subtile[:count]]
    else: raise ValueError("Deferred geometry")
    return [{"kind":"disk","x":round(x+0.5,13),"y":round(y+0.5,13),"r":RADIUS} for x,y in p]


def _measure(parts,stratum):
    if stratum=="disks":
        area=math.fsum(math.pi*s["r"]**2 for s in parts)
        outer=max((math.hypot(s["x"]-.5,s["y"]-.5)+s["r"] for s in parts),default=0)
        gap=min((math.hypot(a["x"]-b["x"],a["y"]-b["y"])-a["r"]-b["r"]
                 for a,b in combinations(parts,2)),default=None)
        min_feature=2*RADIUS
    elif stratum=="annuli":
        area=math.fsum(math.pi*(s["r"]**2-s["inner"]**2) for s in parts)
        outer=max(s["r"] for s in parts)
        gap=min(b["inner"]-a["r"] for a,b in zip(parts,parts[1:]))
        min_feature=min(s["r"]-s["inner"] for s in parts)
    else:
        s=parts[0]
        area=s["length"]*(s["left_half"]+s["right_half"])
        outer=math.hypot(s["length"]/2,max(s["left_half"],s["right_half"]))
        gap=None
        min_feature=min(s["length"],2*min(s["left_half"],s["right_half"]))
    errors=[]
    if abs(area-AREA)>1e-10: errors.append("continuous area not matched")
    if outer>EXTENT: errors.append("outside centered design extent or exclusion ports")
    if gap is not None and gap<GAP: errors.append("continuous gap below limit")
    if stratum=="disks" and len(parts)!=COUNT: errors.append("bounded placement incomplete")
    return {"continuous_area_m2":area,"outer_extent_m":outer,"min_feature_m":min_feature,
            "min_gap_m":gap,"continuous_refusals":errors}


def generate(variant,replicate=0,split=0):
    """Continuous deterministic manifest. All quantities are in a unit-square SI model."""
    if type(variant) is not str or variant not in REGISTRY:
        raise ValueError("Unknown geometry variant")
    if any(type(v) is not int or not 0<=v<2**32 for v in (replicate,split)):
        raise ValueError("Replicate and split must be uint32")
    seed=[SEEDS[variant[0]],int(variant[1]),replicate,split]
    stratum="optimized" if variant[0]=="E" else "annuli" if variant=="D2" else "strips" if variant[0]=="I" else "disks"
    data={"schema":SCHEMA,"variant":variant,"title":REGISTRY[variant],"stratum":stratum,
          "seed_sequence":seed,"generator":"r03.v1/PCG64","domain_m":[1.0,1.0],
          "continuous_target_area_m2":AREA,"material_id":"stiffness-contrast-2to1",
          "minimum_gap_target_m":GAP,"maximum_extent_m":EXTENT,
          "alias_of":None,"proxy":variant=="I3"}
    if stratum=="optimized":
        data.update(status="DEFERRED",reason="Requires an independently preregistered, equal-budget train/holdout search.",
                    primitives=[],geometry_sha256=None,continuous=None)
    else:
        rng=np.random.Generator(np.random.PCG64(np.random.SeedSequence(seed)))
        parts=_parts(variant,rng)
        measure=_measure(parts,stratum)
        normalized=sorted(parts,key=lambda p:json.dumps(p,sort_keys=True))
        data.update(primitives=normalized,continuous=measure,
                    geometry_sha256=_sha({"domain_m":data["domain_m"],"stratum":stratum,
                                          "material_id":data["material_id"],"primitives":normalized}),
                    status="UNRESOLVED_GEOMETRY" if measure["continuous_refusals"] else "CANDIDATE")
        if variant=="D3" and not measure["continuous_refusals"]:
            data.update(status="ALIAS",alias_of="D1",reason="Order reversal leaves the physical geometry unchanged.")
        elif variant=="I3":
            data["reason"]="Explicit proxy; no verified published benchmark supplied."
    return {**data,"manifest_sha256":_sha(data)}


def rasterize(manifest,n,*,shortest_wavelength=None):
    """Return (array[y,x] of fractions or None, assessment). No solve or rank."""
    if type(n) is not int or not 8<=n<=2048:
        raise ValueError("Grid must be an integer in 8..2048")
    if (shortest_wavelength is not None and
        (type(shortest_wavelength) not in (int,float) or not math.isfinite(shortest_wavelength)
         or shortest_wavelength<=0)):
        raise ValueError("Wavelength must be positive, finite and in meters")
    if type(manifest) is not dict:
        raise ValueError("Expected manifest")
    try:
        seed=manifest["seed_sequence"]
        pinned=generate(manifest["variant"],seed[2],seed[3])
        if _sha(manifest)!=_sha(pinned): raise ValueError("Stale or modified manifest")
    except (IndexError,KeyError,TypeError) as exc:
        raise ValueError("Malformed manifest") from exc
    receipt={"schema":"phipropulsion.geometry-raster.v1","variant":manifest["variant"],
             "manifest_sha256":manifest["manifest_sha256"],"geometry_sha256":manifest["geometry_sha256"],
             "grid":n,"h_m":1/n,"rasterizer":"8by8-midpoint-fraction-v1"}
    if manifest["status"]!="CANDIDATE":
        return None,{**receipt,"status":manifest["status"],"refusals":[manifest.get("reason") or
                     "; ".join(manifest["continuous"]["continuous_refusals"])]}
    f=np.zeros((n,n),dtype=np.float64)
    for s in manifest["primitives"]:
        width=s["length"]/2 if s["kind"]=="strip" else s["r"]
        height=max(s["left_half"],s["right_half"]) if s["kind"]=="strip" else s["r"]
        x0=max(0,math.floor((s["x"]-width)*n))
        x1=min(n,math.ceil((s["x"]+width)*n))
        y0=max(0,math.floor((s["y"]-height)*n))
        y1=min(n,math.ceil((s["y"]+height)*n))
        for iy in range(8):
            y=(np.arange(y0,y1)[:,None]+(iy+0.5)/8)/n-s["y"]
            for ix in range(8):
                x=(np.arange(x0,x1)[None,:]+(ix+0.5)/8)/n-s["x"]
                if s["kind"]=="strip":
                    w=s["left_half"]+(s["right_half"]-s["left_half"])*(x+width)/s["length"]
                    hit=(abs(x)<=width)&(abs(y)<=w)
                else:
                    d=x*x+y*y
                    hit=(d<=width*width)&(d>=s.get("inner",0)**2)
                f[y0:y1,x0:x1]+=hit/64
    measure=manifest["continuous"]
    feature=measure["min_feature_m"]*n
    gap=None if measure["min_gap_m"] is None else measure["min_gap_m"]*n
    wave=None if shortest_wavelength is None else shortest_wavelength*n
    area=float(f.sum())/n**2
    error=abs(area-measure["continuous_area_m2"])/measure["continuous_area_m2"]
    reasons=[]
    if feature<6: reasons.append("fewer than six cells across minimum feature")
    if gap is not None and gap<6: reasons.append("fewer than six cells across minimum gap")
    if wave is None: reasons.append("shortest local wavelength not established")
    elif wave<20: reasons.append("fewer than twenty cells per shortest local wavelength")
    if error>0.01: reasons.append("area mismatch exceeds one percent")
    if float(f.max())>1: reasons.append("overlap exceeds one cell fraction")
    mesh_sha=_sha({"geometry_sha256":manifest["geometry_sha256"],"grid":n,
                   "rasterizer":receipt["rasterizer"],"little_endian_f64_sha256":
                   hashlib.sha256(f.astype("<f8",copy=False).tobytes()).hexdigest()})
    return f,{**receipt,"mesh_sha256":mesh_sha,"cells_per_feature":feature,"cells_per_gap":gap,
              "cells_per_wavelength":wave,"raster_area_m2":area,"relative_area_error":error,
              "status":"UNRESOLVED_RESOLUTION" if reasons else "RESOLUTION_CANDIDATE",
              "refusals":reasons}


def dispositions(n=None,*,shortest_wavelength=None):
    """Complete per-ID disposition; aliases/deferred entries are not samples."""
    rows=[]
    for variant in REGISTRY:
        m=generate(variant)
        rows.append(m if n is None else {"variant":variant,"title":m["title"],"stratum":m["stratum"],
                                        **rasterize(m,n,shortest_wavelength=shortest_wavelength)[1]})
    return rows
