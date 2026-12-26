# Routing a set of destination frontiers

Call `gnn-router validate topology.json` to obtain the checked `topology_digest`, the same-tick schedule and the installed `runtime` identity. The identity records the package version and the distribution, version, entry point and installed RECORD digest of each enabled reducer or transform. Some distribution formats omit RECORD and report a null digest. Operators are responsible for installing trusted, deterministic extensions.

Send a JSON request on standard input to `gnn-router route-batch topology.json`. The request and result follow the packaged [batch request schema](../src/gnn_router/schemas/batch.schema.json) (`gnn-route-batch/v1`) and [batch result schema](../src/gnn_router/schemas/batch-result.schema.json) (`gnn-route-batch-result/v1`). Copy the runtime and topology digest directly from the validation receipt. Each frontier selects one participant, a nonnegative tick, and its candidate source messages. In the thermometer example, the destination is `station`. This command prints the same delivery IDs as filtered `route` calls for each destination.

```sh
gnn-router validate examples/thermometers.json > validation.json
python - <<'PY' | gnn-router route-batch examples/thermometers.json
import json
from pathlib import Path

receipt = json.loads(Path("validation.json").read_text())
messages = json.loads(Path("examples/thermometer-messages.json").read_text())
print(json.dumps({
    "schema": "gnn-route-batch/v1",
    "runtime": receipt["runtime"],
    "topology_digest": receipt["topology_digest"],
    "frontiers": [{"participant": "station", "tick": messages[0]["tick"], "messages": messages}],
}))
PY
```

The result uses `gnn-route-batch-result/v1`. Results follow request order and include every requested destination, including empty deliveries. The router validates the topology once for the batch. Duplicate destinations, changed identities and invalid messages fail the entire request with exit status 2. The caller can discard the failed batch without committing partial deliveries.
