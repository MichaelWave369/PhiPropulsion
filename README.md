# ΦPropulsion · Operation First Momentum
PHI369 Labs · CPU scalar-wave research · MIT

A local numerical observatory for a fixed linear scalar membrane. Its results describe that model only. It does not simulate thrust, launch, flight, physical apparatus, or electromagnetic hardware.

Start with [the research charter](docs/charter.md) and [the numerical scope](docs/mathematics.md). The Windows target is a local Python 3.12 virtual environment. In an activated environment, install the pinned NumPy wheel with `python -m pip install --only-binary=:all: -r requirements-lock.txt`. Run `python -m unittest discover -s tests -v` and `python -m phipropulsion scope` in the checkout. Tests run offline after dependencies are present.
