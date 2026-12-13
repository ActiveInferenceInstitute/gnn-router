# From labels to a routing receipt

[Cover image](manuscript/figures/cover.svg) · [Manuscript](manuscript/README.md) · [Documentation](README.md)

The two thermometers describe the same events in different orders. Read the cold coordinate by name before comparing reductions.

| PDF page | Illustration | How to read it |
| --- | --- | --- |
| 2 | [Alignment](manuscript/figures/alignment.svg) | The indoor source supplies warm then cold. Reading slot zero as cold would lower the weighted cold estimate from 0.75 to 0.70. |
| 3 | [Two questions](manuscript/figures/reducers.svg) | The three-to-one weighted pool gives 0.75. The likelihood product with a uniform prior gives 6/7. Conditional independence is an assumption about the sensors. |
| 4 | [Audit trail](manuscript/figures/identity.svg) | Reversing the input list retains the delivery identity. Removing the permutation, reusing an evidence ID or assigning another agent’s action fails a different check. |
| 5 | [Elapsed time](manuscript/figures/batch.svg) | For eight destinations, the archived comparison uses one process for a batch and eight for separate calls. The bars start at zero. |

## Check the interpretation

The [fixture results](manuscript/evidence.json) supply the probabilities, delivery ID, ranks and refusals. The [batch measurement](manuscript/batch-measurement.json) supplies the medians and process counts. Each cover strand carries one percentage point of weighted mass. After label alignment, the outdoor sensor contributes 60 cold and 15 warm units. The indoor sensor contributes 15 cold and 10 warm units.

See the [protocol](protocol.md) for the conditions on evidence IDs, the [scheduling guide](scheduling.md) for ranks and the [reproduction guide](reproduction.md) to replay the fixtures. A matching ID checks deterministic construction. It cannot establish physical sensor independence.

## Rebuild the opening sequence

Use the [publication instructions](manuscript/README.md#publication) to select the renderer. From the repository root, remove the `--check` flag below to regenerate all five SVGs after reviewing a deliberate measurement change.

```sh
PYTHONPATH="$CORE/scripts" python3 scripts/illustrate.py --check
```

The [generator](../scripts/illustrate.py) reads retained inputs. The byte check detects stale art. Reproducing the underlying experiments is a separate step.
