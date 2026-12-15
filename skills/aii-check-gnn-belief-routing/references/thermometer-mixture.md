# Check GNN belief routing with a pinned fixture

From the pinned `gnn-router` checkout, use the example topology and records.

```sh
gnn-router validate examples/thermometers.json
gnn-router explain examples/thermometers.json --messages < examples/thermometer-messages.json
gnn-router route examples/thermometers.json < examples/thermometer-messages.json
```

Write each contribution as a label-to-probability map, reorder it to the
destination labels, and compute the weighted normalized mixture manually.
Check that the reported delivery includes both source evidence IDs. For a
fixed exact batch, compare replays' delivery digests.

For the nearby control, copy the topology. Reverse the labels on the
`indoor.belief` port to `["cold", "warm"]`. Copy the messages and reverse
only the `reading-B` numeric payload to `[0.6, 0.4]` so the same values stay
bound to the same labels. Route both copies together with
`gnn-router route thermometers-reordered.json < thermometer-messages-reordered.json`.
Check the same two contributors and destination belief `[0.75, 0.25]`. Its
input identity can change.

For the rejected control, copy the topology and set the `indoor.belief` labels
to `["cold", "cold"]`. Run `gnn-router validate thermometers-duplicate.json`.
The pinned command exits `2` and reports that labels must be unique nonempty
strings. Retain that exit and diagnostic with the replay.

## Explain normalization and contributor identity separately

For each contributor, record its source evidence ID and one labelled probability map alongside the topology weight. Compute the destination numerator and total weight independently. If both cases yield the same normalized vector, compare their contributor lists and destination route as well. Equal vectors can result from different source records. The reordered-copy check preserves the labelled values and may change the input digest.
