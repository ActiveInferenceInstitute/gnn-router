# Routing model instances and messages

## The process boundary

A topology is JSON with `schema: "gnn-topology/v1"`, a `participants` array, and a `routes` array. Each participant has a unique ASCII identifier and a map of named ports. A route connects one outbound `participant.port` to one inbound `participant.port`. The topology is a separate artifact so one model source can participate in multiple experiments. Upstream `agent_edges` describes structure inside a GNN model. Cross-instance routes are declared explicitly.

`gnn-router validate-envelopes TOPOLOGY` reads a batch on stdin and checks source ports, payloads, ticks, identifiers, and evidence, including for terminal outputs. It returns `valid`, `count`, and the original topology digest. Callers can use it before saving initial inputs or participant results. Route transforms and reducers run only when delivering a batch.

An outbound batch is one JSON array. Each envelope has a unique `id` within its `run_id`, a `source` endpoint, nonnegative integer `tick`, and any strict JSON `payload`. `evidence_ids` defaults to the message ID. Participants deriving observations from prior messages should propagate the underlying evidence IDs. The caller submits all ready messages that can reach the same target at the same tick together. The router has no queue between invocations.

`route` emits an array of deliveries on stdout. A delivery retains direct parent message IDs, full input-envelope digests, all underlying evidence IDs, ordered source ports and topology edge indices, and the reduction operation. For multiple sources, `source` names the first source and `provenance.sources` contains every contributor. `id` is the SHA-256 digest of all other canonical delivery fields. The topology receipt binds its full declaration, model source digests and canonical model record digests. Canonical JSON uses sorted object keys, UTF-8, compact separators, finite numbers, and the Python JSON numeric spelling. Integer-typed schema fields accept a JSON number with zero fractional part such as `2.0`, matching Draft 2020-12; integer-typed payload schemas require the JSON integer spelling. Replaying identical inputs and pinned, pure plugins reproduces the same IDs.

`route --participant NODE --tick N` selects deliveries for a coordinator while preserving the complete topology digest and edge positions. `explain --messages` gives the selected edges, condition rejections, tick-limit decisions and delivered values. A routing failure returns status 2 and an error object on stderr. Command-line usage
errors (an unknown flag, a missing argument) also exit 2, but they are reported by
the argument parser as usage text on stderr without an error object. An empty array
is a successful routing outcome.

## Scientific port contracts

`schema` is one of `array`, `object`, `string`, `integer`, `number`, `boolean`, or `any`. `shape` and ordered `axes` apply to array payloads only; first-axis `labels` apply to
array and categorical integer payloads; `unit` and `clock` refine any port. Ordered labels on an integer-valued port describe a zero-based categorical index. Array payloads must match their declared shape and label count. A matching number of labels does not establish matching semantics.

A model participant references an upstream record, Markdown source, or both. Paths resolve relative to the topology. The library `Topology` constructor defaults its directory to the current working directory, so embedders loading a topology from elsewhere must pass its directory; the CLI passes the topology file's parent directory. A source plus a record permits independent verification offline. With only a retained record, the source digest is the producer's assertion. The optional `record_sha256` binds the canonical record itself. Records must be compliant and match a qualified reader profile. The v6.0.0 profile retains historical records from distributions that omitted a source revision. Each 2026.12.12 profile requires its exact qualified Git commit, including for an otherwise identical source. Use a VCS-pinned reader to obtain a complete identity. All bound ports name an existing variable. Positive concrete dimensions in the record constrain the declared shape, rank, alphabet, and categorical integer range even when labels are omitted. A record `data_type` must match the port schema; higher-rank variables require an array port, and scalar ports require a one-element variable except for categorical integer indices. [Qualified reader profiles and records](../examples/reader-profiles/README.md)

An integer variable with dimensions `[1]` and the model ontology annotation
`Time` carries a scalar timestep unless the port declares labels. The
dimension describes one value, not a categorical range of `0` only.
Declared labels and other categorical integer ports retain their
zero-based bounds.

```json
{
  "id": "observer",
  "model": {"record": "observer.record.json", "source": "observer.gnn.md"},
  "ports": {
    "state": {"direction":"out","schema":"array","variable":"s","shape":[2],
              "axes":["state"],"labels":["quiet","active"],"clock":"step"}
  }
}
```

## Routes, conditions, and bounded cycles

Callers embedding the router in Python must use string object keys throughout
the topology, messages and plugin results. For example, `{1: 3}` and
`{"1": 3}` are distinct Python mappings that serialize to the same JSON.
Only the second is admissible. This keeps condition evaluation and the
identity of a replayed delivery consistent.

A missing condition always matches. `"when":{"path":["reading",0,"flag"],"equals":true}` walks object keys and array indices and tests strict JSON equality. Missing paths do not match. A direct route preserves source metadata. Use `"transform":{"kind":"relabel"}` to reorder a labeled vector or translate a categorical index. An optional bijective label `map` names equivalent categories when the two ports use different words, or `"transform":{"kind":"scale","factor":0.01,"offset":0}` for a declared unit conversion. A custom trusted transform owns its explicitly selected conversion.

A route's optional nonnegative `delay` advances logical time. Every feedback cycle needs a positive delay and topology `max_ticks`. The last tick is inclusive. Delivery beyond that horizon is suppressed. A zero-delay edge is valid as part of an acyclic immediate dependency graph.

A coordinator can read the participant ranks from `gnn-router explain TOPOLOGY --schedule` or from the `schedule` field of `validate`. Rank zero includes isolated participants and same-tick sources. Each zero-delay edge advances rank by at least one. Delayed edges constrain later ticks. The complete [scheduling contract](scheduling.md) includes the receipt and compatibility details.

## Choose the receiving port's reducer

| Reducer | Contract |
| --- | --- |
| `single` | Accept one message per run, tick and target. Competing messages produce a diagnostic. |
| `passthrough` | Deliver each message independently, preserving its provenance. |
| `collect` | Deliver an array in route declaration order, then source message ID. Declare destination schema `array` and optionally `items`. For labeled or shaped incoming arrays, put their labels, axes and shape under `item_port`. |
| `mixture` | Mix normalized probability vectors with identical aligned alphabets. Supply nonnegative source `weights` or use equal weights; participating weights are normalized. |
| `bayes` | Combine a normalized `prior` with nonnegative likelihood vectors over the same hypothesis labels. Declare `independent:true` for conditional independence given the hypothesis. |

A normalized input has every coordinate in the closed interval [0, 1].
Only the total has a rounding tolerance. Its absolute error must be less
than `1e-9`. Thus `[0.5, 0.5000000005]` is a valid mixture input, while
`[1.0000000005, 0]` is neither a probability vector nor a valid prior.
### Check the order of a likelihood vector

Let the receiver use state order `[dry, wet]` and prior `[0.4, 0.6]`.
The observation likelihoods are rows of a column-stochastic matrix.

| Observation | Dry | Wet | Sender payload in wet, dry order | Posterior probability of dry |
|---|---:|---:|---|---:|
| No rain | 0.9 | 0.2 | `[0.2, 0.9]` | 3/4 |
| Rain | 0.1 | 0.8 | `[0.8, 0.1]` | 1/13 |

A `relabel` transform restores receiver order before the Bayes reducer
multiplies each likelihood by its prior mass. For rain, the dry mass is
0.04 and the total mass is 0.52. Their ratio is 1/13. The
[routing test](../tests/test_router.py) checks both rows and the delivery
identities. The sender selects the observation row. The router only
receives the labeled vector, so it cannot establish a reader's matrix
orientation from that vector alone.

Bayesian likelihoods are nonnegative relative weights. With a fair prior,
the likelihood vector `[3, 1]` yields posterior `[0.75, 0.25]` up to
rounding. No input is clipped to pass these checks.

The probabilistic reducers reject reused evidence IDs. Bayesian reduction computes in log space and rejects zero total evidence. For example, prior `[0.6,0.4]` with likelihoods `[0.8,0.2]` and `[0.5,1.0]` yields posterior `[0.75,0.25]`. Local posteriors already incorporate their own priors. Send likelihoods explicitly when the chosen operation is Bayes.

## Extend through installed plugins

Operators install a trusted distribution in the router environment. Its entry-point group is `gnn_router.transforms` or `gnn_router.reducers`. Enable installed names with the comma-separated environment variable `GNN_ROUTER_TRANSFORMS` or `GNN_ROUTER_REDUCERS`. A topology cannot enable or import Python code on its own. A configuration object names the operation with `kind` and carries its options.

A transform accepts `(payload, config)` and returns a JSON value. A reducer accepts `(envelopes, config)` and returns a JSON value after receiving a deterministic sequence of transformed messages. The router checks the result against the target port. Embed with `Topology(spec, reducers=functions)` then `route(topology, batch, reducers=functions)`; transforms follow the same interface. Keep plugins pure, identify their version in experiment metadata, and place provider, filesystem and long-running calls in the coordinator's participant adapters.

## Schema artifacts

The installed package carries six Draft 2020-12 JSON Schemas under `gnn_router/schemas/`: [topology](../src/gnn_router/schemas/topology.schema.json), [outbound envelope](../src/gnn_router/schemas/envelope.schema.json), [delivered message](../src/gnn_router/schemas/delivery.schema.json), [same-tick schedule](../src/gnn_router/schemas/schedule.schema.json), [batch request](../src/gnn_router/schemas/batch.schema.json), and [batch result](../src/gnn_router/schemas/batch-result.schema.json). The compiler additionally verifies cross-references, linked scientific metadata, model provenance, cycles, and reduction rules.

## Verify Connector CIR agent ownership

A topology can embed the `ownership` object emitted by `gnn-connector catalog --cir GRAPH.json` in `cir_ownership`, keyed by its exact `graph_id`. A participant's `cir_agent` selects that graph ID and one agent's `node_id`. An individual port's `cir_slot` declares its CIR node ID and one Connector role: `actions`, `observations`, or `preferences`. These are structural ownership claims from the supplied CIR graph. Scientific meaning, labels and clock still require the ordinary port contract.

The [two-agent topology](../examples/cir/ownership-topology.json) includes the real export from Connector's `tests/fixtures/cir/two_agent_coordination.cir.json`. Alice owns action `v:u_a`, and Bob observes `v:o_b`. Change Alice's action binding to `v:u_b` to see validation reject Bob's action. To inspect the checked bindings, run:

```sh
gnn-router explain examples/cir/ownership-topology.json
```

The response names each graph, selected agent, bound slot and role, and the digest of the complete ownership projection. The topology digest covers the inline projection and selections, so the coordinator can replay without a Connector installation. The CIR graph ID identifies the source graph, and the GNN Markdown source digest identifies the original model bytes. For independent confirmation of a projection, regenerate it from the retained CIR graph with the Connector producer and compare canonical ownership digests.
