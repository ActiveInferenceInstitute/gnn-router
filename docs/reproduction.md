# Verify a routing change

```sh
PYTHON="$(uv python find 3.14)" ./run.sh
PYTHON="$(uv python find 3.15)" ./run.sh
uv build
PYTHONPATH=src python3 scripts/measure.py > /tmp/router-paper-evidence.json
diff -u docs/manuscript/evidence.json /tmp/router-paper-evidence.json
```

The suite exercises canonical delivery identity across batch permutations, rejection of repeated Bayesian evidence, explicit transforms, port ownership, positive-delay feedback and rank compilation including parallel edges and isolated vertices. The paper receipt binds the checked inputs and control outcomes. Its chart can be regenerated in a separate environment using the [figure script](../scripts/plot_evidence.py) and the pins in [scripts/requirements-figures.txt](../scripts/requirements-figures.txt) (Matplotlib 3.10.8).

Run `python scripts/measure_batch.py` with the installed router on PATH to compare eight single-destination processes with one batched process. The measurement checks full delivery equality before reporting medians. See the [published experiment](manuscript/03_results.md).

The router owns topology and envelope semantics. An orchestrator owns queues, adapters and operator state. A viewer consumes declarative topology or a coordinator's exported trace. The [upstream reader pin](../.github/GNN.md) identifies the scientific parser used for source-backed bindings.
