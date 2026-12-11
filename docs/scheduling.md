# Compile same-tick execution ranks

```sh
gnn-router explain examples/thermometers.json --schedule
```

The JSON receipt identifies `gnn-route-schedule/v1`, binds `topology_digest` to the checked declaration and retained model records, and assigns `indoor: 0`, `outdoor: 0` and `station: 1` in its `ranks` object. The wheel ships a [JSON Schema](../src/gnn_router/schemas/schedule.schema.json). Router 0.2 adds this receipt to `validate`. The existing topology and delivery digests retain their v1 definitions.

Each node's rank is the length in edges of its longest incoming zero-delay path. A source or isolated participant has rank zero. The compiler processes all zero-delay dependencies, including conditional edges whose run-time outcomes are unknown. Same-rank vertices have no zero-delay precedence relationship. A consumer still has to collect all available messages for the same receiving port, run and tick before reduction.

A positive delay advances the delivery tick by that many steps. Feedback requires a finite inclusive tick bound. A zero-delay cycle fails validation. Adding or removing a delayed edge may therefore alter both the topology digest and permitted future deliveries while leaving same-tick ranks intact.
