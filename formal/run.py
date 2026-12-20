"""Check fixed SMT-LIB text with an existing local libz3; no installation."""
import ctypes as c
from ctypes.util import find_library
from pathlib import Path
import sys

library=sys.argv[1] if len(sys.argv)==2 else find_library("z3")
if not library:
    print("Z3 unavailable; optional solver gate not run. Rational tests are separate.")
    sys.exit(0)
z=c.CDLL(library)
p=c.c_void_p

def fn(name,args,restype):
    f=getattr(z,name)
    f.argtypes,f.restype=args,restype
    return f

v=[c.c_uint() for _ in range(4)]
fn("Z3_get_version",[c.POINTER(c.c_uint)]*4,None)(*(c.byref(x) for x in v))
print("Z3",".".join(str(x.value) for x in v),flush=True)
cfg=fn("Z3_mk_config",[],p)()
ctx=fn("Z3_mk_context",[p],p)(cfg)
fn("Z3_del_config",[p],None)(cfg)
try:
    raw=fn("Z3_eval_smtlib2_string",[p,c.c_char_p],c.c_char_p)(
        ctx,Path(__file__).with_name("contracts.smt2").read_bytes())
    checks=raw.decode().split()
    print("positive symmetric face / one-mode energy / receipt predicate:", *checks)
    if checks!=["sat","unsat"]*3: sys.exit("Unexpected solver result")
finally:
    fn("Z3_del_context",[p],None)(ctx)
