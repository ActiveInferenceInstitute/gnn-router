# gnn-router

**Preprint** · [DOI 10.5281/zenodo.25644677](https://doi.org/10.5281/zenodo.25644677) · [Methods manuscript](docs/manuscript/README.md)

**Cite v2026.12.16** · [Version DOI 10.5281/zenodo.25308264](https://doi.org/10.5281/zenodo.25308264) · [All versions](https://doi.org/10.5281/zenodo.25308263) · [Source and Python packages](https://github.com/ActiveInferenceInstitute/gnn-router/releases/tag/v2026.12.16)

Wire separately authored Generalized Notation Notation models, services, and human participants through named input and output ports. The router validates the topology and turns one batch of outbound messages into a deterministic array of deliveries. It runs on Python 3.14 or 3.15 using the standard library.

[Try two thermometers](#try-a-weighted-belief-exchange-from-a-checkout) · [Check model bindings](#connect-a-gnn-model) · [Read the protocol](docs/protocol.md)

Use the router to decide where a batch goes and how messages combine.
For a running experiment with retries and a journal, use
[gnn-orchestrate](https://github.com/ActiveInferenceInstitute/gnn-orchestrate).
To inspect the declared routes before any delivery, use
[gnn-viz](https://github.com/ActiveInferenceInstitute/gnn-viz).

## Install a release

Use Python 3.14 or 3.15 on Linux and an authenticated GitHub CLI with access
to [the repository releases](https://github.com/ActiveInferenceInstitute/gnn-router/releases).
The commands below select the latest wheel. To reproduce a study, set
`tag` to its published tag before downloading. Keep the tag and the wheel
digest with the result. Checkout examples use files from this repository.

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
uv sync --locked --python 3.14
uv run --locked gnn-router validate examples/thermometers.json
uv run --locked gnn-router explain examples/thermometers.json --messages < examples/thermometer-messages.json
uv run --locked gnn-router route examples/thermometers.json < examples/thermometer-messages.json
```

Check the single delivery to `station.belief` at tick zero. The
[topology](examples/thermometers.json) puts cold first at the station.
The [messages](examples/thermometer-messages.json) put cold first outdoors
and second indoors. Relabeling therefore gives a cold probability of
`(3 × 0.8 + 0.6) / 4 = 0.75`. The warm coordinate rounds to 0.25.

Inspect `parents` and `evidence_ids` for both readings. The router reports
a successful empty batch as `[]`. For invalid input check the exit code
and standard error before consuming stdout. See the [protocol](docs/protocol.md)
for the different assumptions behind Bayesian likelihood reduction.

## Connect a GNN model

Produce a model record with a qualified GNN reader and reference it together with the original file in the participant's model binding. Ports bind to named variables. To read Markdown directly, set `GNN_ROUTER_READER` to the Python executable of the separately installed reader. The [compatibility fixtures](examples/reader-profiles/README.md) cover the historical v6.0.0 release and five qualified CalVer reader commits.

```sh
/path/to/gnn/python -m gnn.model_record sensor.gnn.md --compact > sensor.record.json
gnn-router describe-model sensor.record.json
```

See the [routing protocol](docs/protocol.md) for model bindings, arrays, evidence, conditions, feedback, and plugins, or [upstream model records](https://github.com/ActiveInferenceInstitute/Generalized_Notation_Notation/blob/v6.0.0/src/gnn/model_record.py) for producer semantics. The sibling coordinator uses this same JSON process interface to advance a run.

## Local qualification

Use the [local qualification procedure](AGENTS.md#qualify-changes-locally)
before merging ordinary changes. Build the wheel and source distribution
with `uv build` for a release. The release contains the router and its
versioned JSON Schemas.

See [batch routing](docs/batching.md) for running several destinations against one validated topology and plugin set. [Changes](CHANGELOG.md) and [citation metadata](CITATION.cff) accompany the calendar-versioned distributions.

[Contributing](https://github.com/ActiveInferenceInstitute/.github/blob/main/CONTRIBUTING.md) · [Security policy](https://github.com/ActiveInferenceInstitute/.github/blob/main/SECURITY.md)

## Active Inference Skills

See the [repository skill bundle](skills/README.md) for portable procedures, their source revisions, and installation instructions.
