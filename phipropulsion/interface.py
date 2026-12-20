"""A benign 1D scalar impedance check embedded in the 2D solver."""
import math
import numpy as np
from .solver import solve


def probe(n=128):
    if type(n) is not int or not 64<=n<=256:
        raise ValueError("Interface smoke grid outside bounds")
    x=(np.arange(n)+.5)/n
    initial=1e-3*np.exp(-((x-.18)/.047)**2)
    velocity=2*(x-.18)/.047**2*initial
    dt=.4/n
    steps=math.floor(.77/dt)
    j=int(.3*n)
    def line(values): return np.repeat(values[:,None],n,axis=1)
    def run(stiffness):
        samples=[]
        def sample(i,t,u): samples.append(u[j,0])
        solve(n,steps,dt,boundary="neumann",stiffness=stiffness,
              initial=line(initial),velocity=line(velocity),observer=sample)
        return np.asarray(samples)
    baseline=run(1.0)
    jump=run(line(np.where(x<.55,1.0,2.0)))
    t=dt*np.arange(len(baseline))
    incident=(t>=.055)&(t<=.20)
    window=(t>=.49)&(t<=.74)
    observed=float(np.min((jump-baseline)[window])/np.max(baseline[incident]))
    analytical=(1-math.sqrt(2))/(1+math.sqrt(2))
    return {"n":n,"analytical_displacement_reflection":analytical,
            "measured_peak_proxy":observed,"absolute_error":abs(analytical-observed),
            "classification":"NUMERICAL_VERIFICATION","scope":"Single normal-incidence scalar interface; no open-boundary certification."}
