# ΦPropulsion · Operation First Momentum
PHI369 Labs · CPU scalar-wave research · MIT

A local numerical observatory for a fixed linear scalar membrane. Its results describe that model only. It does not simulate thrust, launch, flight, physical apparatus, or electromagnetic hardware.

Start with [the research charter](docs/charter.md) and [the numerical scope](docs/mathematics.md). The Windows target is a local Python 3.12 virtual environment. In an activated environment, install the pinned NumPy wheel with `python -m pip install --only-binary=:all: -r requirements-lock.txt`. Run `python -m unittest discover -s tests -v` and `python -m phipropulsion scope` in the checkout. Tests run offline after dependencies are present.

## Run the numerical baseline

After installing the pinned CPU dependency, run the smoke benchmark and bounded pilot:

```powershell
python -m phipropulsion benchmark --profile smoke
python -m phipropulsion pilot runs/pilot
python -m http.server 8765 --bind 127.0.0.1 --directory observatory
```

Open http://127.0.0.1:8765/ and select runs/pilot/preview.json in the importer. The server only serves the static observatory, never runs commands. Ctrl+C stops it. See [campaign scope](docs/campaign.md), [offline adapters](docs/r09.md), and the [deferred extension boundary](docs/em-extension.md).

For an explicit bounded homogeneous queue, use
`python -m phipropulsion run --manifest examples/scalar-queue.json --directory runs/queue`.
The queue does not look up remote models or admit underresolved geometry as evidence.

[Rung-by-rung verification receipts and audit](docs/rung-receipts.md).
