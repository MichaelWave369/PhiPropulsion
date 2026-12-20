"""Synthetic scalar test sources and measured positive-work normalization."""
import math
import numpy as np
from .ledger import run_ledger

KINDS=("tone","pulse","broadband")


def drive(n,kind="tone",seed=0,amplitude=1.0):
    if type(n) is not int or not 16<=n<=128 or type(seed) is not int or not 0<=seed<2**32:
        raise ValueError("Bad grid or seed")
    if kind not in KINDS or not math.isfinite(amplitude) or not 0<=amplitude<=100:
        raise ValueError("Invalid drive")
    x=(np.arange(n)+0.5)/n
    xx,yy=np.meshgrid(x,x,indexing="ij")
    region=(xx<=0.18)
    shape=np.exp(-((xx-0.11)**2+(yy-0.5)**2)/0.004)*region
    shape/=shape.sum()/n**2
    phase=np.random.Generator(np.random.PCG64(seed)).uniform(0,2*np.pi,5)

    def force(t):
        q=t/0.8
        if not 0<=q<=1: return np.zeros_like(shape)
        env=math.sin(math.pi*q)**4
        if kind=="pulse": oscillation=1.0
        elif kind=="tone": oscillation=math.sin(2*math.pi*2*t)
        else: oscillation=sum(math.sin(2*math.pi*f*t+p) for f,p in zip((0.5,1,1.5,2,3),phase))/5
        return amplitude*env*oscillation*shape
    return force


def _positive(receipt):
    return float(receipt["terms_J"]["W_plus"])


def simulate(n=32,*,kind="tone",seed=0,mode="fixed",target=0.0001,material=None,capture_frames=False):
    if type(n) is not int or not 16<=n<=128 or mode not in ("fixed","matched_work"):
        raise ValueError("Unsupported scalar run")
    if type(target) not in (float,int) or not 1e-8<=target<=0.01:
        raise ValueError("Unusable work normalization target")
    x=(np.arange(n)+0.5)/n
    receiver=np.broadcast_to(np.where(x[:,None]>=0.86,2.0,0.0),(n,n))
    steps=12*n
    dt=2.0/steps
    material=1.0 if material is None else material
    points=[];inputs=[];times=[];frames=[]

    def calc(amp,collect=False):
        f=drive(n,kind,seed,amp)
        def collect_at(k,t,u):
            times.append(t); points.append(float(u[int(0.88*n),n//2])); inputs.append(float(f(t)[int(0.11*n),n//2]))
            if capture_frames and k%(3*n)==0:
                frames.append({"time_s":t,"values":u.ravel().tolist()})
        kwargs=dict(stiffness=material,damping=receiver,receiver_damping=receiver,force=f)
        if collect: kwargs["observer"]=collect_at
        return run_ledger(n,steps,dt,**kwargs)
    amp=1.0
    pilot=None
    if mode=="matched_work":
        trial=calc(1.0)
        pilot=_positive(trial["receipt"])
        if not trial["receipt"]["conservation_passed"] or not math.isfinite(pilot) or pilot<=1e-12:
            raise ValueError("Unusable normalization pilot")
        amp=math.sqrt(target/pilot)
    result=calc(amp,True)
    work=_positive(result["receipt"])
    normalized=mode=="fixed" or (math.isfinite(work) and abs(work-target)<=target*0.005)
    return {**result,"source":dict(kind=kind,classification=mode,dt_s=dt,amplitude=amp,seed=seed,
                                    pilot_W_plus_J=pilot,achieved_W_plus_J=work,
                                    target_W_plus_J=target if mode=="matched_work" else None,
                                    accepted=bool(normalized)),
            "sensor_m":points,"drive_density_N_m2":inputs,"time_s":times,"frames":frames}
