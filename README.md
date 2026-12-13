# gnn-router

Wire separately authored Generalized Notation Notation models, services, and human participants through named input and output ports. The router validates the topology and turns one batch of outbound messages into a deterministic array of deliveries. It runs on Python 3.14 or later using the standard library.

## Install a release

Use Python 3.14 or 3.15 on Linux and an authenticated GitHub CLI with access
to [the repository releases](https://github.com/ActiveInferenceInstitute/gnn-router/releases).
These commands select the latest published release. You can set the tag to
any published release listed for the repository. The checkout instructions
below are available before the first release.

```sh
repo=ActiveInferenceInstitute/gnn-router
tag="$(gh release view --repo "$repo" --json tagName --jq .tagName)"
downloads="$(mktemp -d)"
gh release download "$tag" --repo "$repo" --pattern 'gnn_router-*-py3-none-any.whl' --dir "$downloads"
uv tool install --python 3.14 --no-index "$downloads"/gnn_router-*-py3-none-any.whl
```

[Documentation and examples](docs/README.md) · [Methods manuscript](docs/manuscript/README.md)

## Try a weighted belief exchange from a checkout

```sh
uv tool install --from . gnn-router
gnn-router validate examples/thermometers.json
gnn-router explain examples/thermometers.json --messages < examples/thermometer-messages.json
gnn-router route examples/thermometers.json < examples/thermometer-messages.json
```

Two sensors send distributions with opposite label order. One explicit reorder aligns them before a 3:1 weighted mixture. The station receives probabilities 0.75 for cold and 0.25 for warm, both evidence IDs, and a hash covering the delivery. To integrate likelihood messages with an explicit prior, use the Bayesian reducer in the [protocol guide](docs/protocol.md).

## Connect a GNN model

Produce a model record with a qualified GNN reader and reference it together with the original file in the participant's model binding. Ports bind to named variables. To read Markdown directly, set `GNN_ROUTER_READER` to the Python executable of the separately installed reader. The [compatibility fixtures](examples/reader-profiles/README.md) cover both the historical v6.0.0 release and one exact pre-release CalVer source commit.

```sh
/path/to/gnn/python -m gnn.model_record sensor.gnn.md --compact > sensor.record.json
gnn-router describe-model sensor.record.json
```

See the [routing protocol](docs/protocol.md) for model bindings, arrays, evidence, conditions, feedback, and plugins, or [upstream model records](https://github.com/ActiveInferenceInstitute/Generalized_Notation_Notation/blob/v6.0.0/src/gnn/model_record.py) for producer semantics. The sibling coordinator uses this same JSON process interface to advance a run.

## Local qualification

Run `PYTHON="$(uv python find 3.14)" ./run.sh` on Linux. Repeat with 3.15. Build the wheel and source distribution with `uv build`. The release contains the router and its versioned JSON Schemas.

See [batch routing](docs/batching.md) for running several destinations against one validated topology and plugin set. [Changes](CHANGELOG.md) and [citation metadata](CITATION.cff) accompany the calendar-versioned distributions.

[Contributing](https://github.com/ActiveInferenceInstitute/.github/blob/main/CONTRIBUTING.md) · [Security policy](https://github.com/ActiveInferenceInstitute/.github/blob/main/SECURITY.md)

## Active Inference Skills

See the [repository skill bundle](skills/README.md) for portable procedures, their source revisions, and installation instructions.
