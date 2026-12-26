# Label order, evidence interpretation and ownership change the outcome

The outdoor source encodes cold then warm as 0.8 and 0.2. The indoor source encodes warm then cold as 0.4 and 0.6. With the indoor entry reordered, the station computes (3 × 0.8 + 0.6) / 4 = 0.75. Both sensors receive rank zero and the station receives rank one. Reversing the order of the input batch preserves the delivery identifier.

![Reported probabilities after aligning the labels of both input vectors to cold and warm. The bottom row shows the receiving station's 3:1 linear mixture.](figures/label-alignment.png)

Under the explicitly different interpretation of these numbers as likelihoods, a uniform prior gives unnormalized masses of 0.24 and 0.04. Normalization yields 6/7 and 1/7. Relabeling both messages with a shared evidence identifier causes the Bayesian reduction to fail. Removing the declared reorder fails at topology compilation, before either numerical result can be produced.

The two-agent ownership fixture identifies Alice's action as `v:u_a` and Bob's observation as `v:o_b`. Rebinding Alice's output to Bob's `v:u_b` fails during compilation. The evidence records the ownership projection, exact delivery ID and all three refusal messages.

## Delivery identity across an eight-destination broadcast

On Linux and CPython 3.14.10, routing one scalar message to eight independent destinations produced identical deliveries in eight individual CLI calls and in one batch call. The packaged benchmark ran outside the checkout against the installed wheel on a shared host; the retained measurement was taken with the 2026.12.12 wheel. Across three alternating-order trials, the median elapsed times were 2,058.993 ms and 338.167 ms, respectively. These measurements include interpreter startup, topology validation and JSON handling. The fixture uses one source and a small payload. Timing on a busy host or a network with substantial reducer work may differ. Reproduce with `python scripts/measure_batch.py` and an installed router on PATH. The companion measurement file `docs/manuscript/batch-measurement.json` identifies the topology digest, ordered delivery ID checksum, process counts and runtime version.

## Beacon interpretation across qualified reader commits

The released v6.0.0 reader and all five qualified calendar-version reader records with package version 2026.12.12 classified the same 1,320-byte beacon model as compliant. The five calendar-version records bind the pre-release source `52872d0d0837`, the accepted Core main commit `2bb42d5b8acc`, and the December 15, sensing and matrix revisions (`65363ceda82a`, `7a50479c0f89`, `736e74491cce`). All six recovered the same two-state likelihood matrix, with detection probabilities of 0.2 for the quiet state and 0.8 for the ringing state, and the same uniform prior. Binding each exact record to a participant gave the six profiles distinct topology digests.

Each calendar-version record retains its historical commit, and after the Core repository's public history was rewritten on 24 December 2026, each has a tree-identical current-main commit. The five mappings are:

- pre-release `52872d0d0837` → `cc496f92e2c8`
- accepted Core main `2bb42d5b8acc` → `20989d4af4b5`
- December 15 `65363ceda82a` → `91ef9f80b7ca`
- sensing `7a50479c0f89` → `4d40f90bd995`
- matrix `736e74491cce` → `d009331a0d40`

The released v6.0.0 record similarly retains historical commit `574a43ed2567`, whose tree-identical current-main twin is `fe5f9cc0d717`.
