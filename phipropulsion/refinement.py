"""Time-aligned scalar convergence and a limited normal-incidence reflection probe."""
import argparse
import json
import math
import numpy as np
from .solver import solve


def eigenmode(n,periods=2):
    if type(n) is not int or n%8 or not 16<=n<=512 or periods not in (1,2):
        raise ValueError("Grid must be a permitted multiple of eight")
    omega=math.pi*math.sqrt(2)
    duration=periods*2*math.pi/omega
    steps=5*n
    dt=duration/steps
    x=(np.arange(n)+0.5)/n
    amplitude=0.001*np.outer(np.sin(math.pi*x),np.sin(math.pi*x))
    errors=[]; norms=[]
    def capture(i,t,u):
        if i%(steps//8): return
        reference=amplitude*math.cos(t*omega)
        errors.append(float(np.sum((u-reference)**2)))
        norms.append(float(np.sum(reference**2)))
    solve(n,steps,dt,initial=amplitude,observer=capture)
    if len(errors)!=9:
        raise ValueError(f"Missing common-time samples: {len(errors)}")
    # Weighted sampled integral, not an unstable per-time normalization.
    weights=[0.5]+[1]*7+[0.5]
    err=math.sqrt(sum(w*e for w,e in zip(weights,errors))/sum(w*e for w,e in zip(weights,norms)))
    return {"n":n,"steps":steps,"dt_s":dt,"duration_s":duration,"sampled_relative_l2":err}


def sweep(grids=(64,128,256,512)):
    if len(grids)<2 or any(b!=2*a for a,b in zip(grids,grids[1:])):
        raise ValueError("Dyadic grid family required")
    result=[eigenmode(n) for n in grids]
    order=[math.log2(a["sampled_relative_l2"]/b["sampled_relative_l2"]) for a,b in zip(result,result[1:])]
    return {"rows":result,"observed_order":order,
            "fine_gate_passed":result[-1]["sampled_relative_l2"]<=1e-3 and 1.8<=order[-1]<=2.2,
            "reference":"smooth square Dirichlet mode, two periods; spatial/temporal co-refinement"}


def time_refinement(n=32):
    """Separate leapfrog error against the same discrete spatial eigenmode."""
    if type(n) is not int or not 16<=n<=128:
        raise ValueError("Invalid temporal reference grid")
    x=(np.arange(n)+.5)/n
    shape=np.outer(np.sin(math.pi*x),np.sin(math.pi*x))
    omega=math.sqrt(8*n*n*math.sin(math.pi/(2*n))**2)
    end=.28
    reference=shape*math.cos(omega*end)
    errors=[]
    for steps in (2*n,4*n,8*n):
        result=solve(n,steps,end/steps,initial=shape)
        errors.append(float(np.linalg.norm(result-reference)/np.linalg.norm(reference)))
    return {"n":n,"errors":errors,"orders":[math.log2(a/b) for a,b in zip(errors,errors[1:])],
            "reference":"time-continuous eigenmode of the fixed discrete operator"}


def resolution(feature,gap,wavelength,n,length=1.0):
    if not all(type(v) in (int,float) and math.isfinite(v) and v>0
               for v in (feature,gap,wavelength,length)) or type(n) is not int or not 16<=n<=512:
        raise ValueError("Resolution evidence must be finite positive")
    h=length/n
    metrics=dict(feature_cells=feature/h,gap_cells=gap/h,wavelength_cells=wavelength/h)
    return {**metrics,"qualified":metrics["feature_cells"]>=6 and metrics["gap_cells"]>=6
            and metrics["wavelength_cells"]>=20}


def reflection_probe(n=80):
    """Normal-incidence educational probe only; not a certified open boundary."""
    if type(n) is not int or not 48<=n<=128: raise ValueError("Invalid probe grid")
    def measure(width,sponge):
        count=n*width
        x=(np.arange(count)+0.5)/n
        g=np.exp(-((x-.35)/.06)**2)*1e-3
        v=2*(x-.35)*g/.06**2
        damping=15*np.maximum(0,(x-.82)/.18)**3 if sponge else 0*np.ones_like(x)
        obs=[]; times=[]
        def sample(i,t,u):
            obs.append(float(u[int(.65*n),0]));times.append(t)
        solve(count,2*n,0.6/n,boundary="neumann",initial=np.repeat(g[:,None],count,axis=1),
              velocity=np.repeat(v[:,None],count,axis=1),stiffness=1.0/width**2,
              damping=np.repeat(damping[:,None],count,axis=1),observer=sample)
        return np.asarray(times),np.asarray(obs)
    t,baseline=measure(2,False)
    _,closed=measure(1,False)
    _,sponged=measure(1,True)
    incident=(t>=.15)&(t<=.48);returning=(t>=.68)&(t<=1.2)
    def ratio(s):
        return float(np.sum((s[returning]-baseline[returning])**2)/np.sum(baseline[incident]**2))
    return {"sponge_reflected_signal_proxy":ratio(sponged),"closed_reflected_signal_proxy":ratio(closed),
            "status":"UNRESOLVED_OPEN_VALIDATION","limit":"single normal-incidence squared-displacement proxy, not directional energy certification"}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile",choices=("smoke","fine"),default="smoke")
    a=parser.parse_args()
    print(json.dumps(sweep((16,32,64) if a.profile=="smoke" else (64,128,256,512)),indent=2))
