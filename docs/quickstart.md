# Route a batch from two thermometers

From a Linux checkout, install the project in an isolated Python environment.

```sh
uv venv --python 3.14 .venv
uv pip install --python .venv/bin/python .
.venv/bin/gnn-router validate examples/thermometers.json
.venv/bin/gnn-router route examples/thermometers.json < examples/thermometer-messages.json
.venv/bin/gnn-router explain examples/thermometers.json --messages < examples/thermometer-messages.json
```

The outdoor sensor supplies cold/warm probabilities of 0.8 and 0.2. The indoor sensor declares warm/cold and supplies 0.4 and 0.6. Its route explicitly reorders the entries. The station's 3:1 mixture assigns 0.75 to cold. Inspect `parents` for the readings, `provenance.sources` for both contributing ports and `id` for the content digest. The final command shows the route decisions alongside the deliveries.

The command reads one complete array on standard input. A successful batch with no matching deliveries emits an empty array. Invalid JSON or a mismatched port contract produces an error on standard error and exits with status 2. [Protocol reference](protocol.md)
