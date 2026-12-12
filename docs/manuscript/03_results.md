# Label order, evidence interpretation and ownership change the outcome

The outdoor source encodes cold then warm as 0.8 and 0.2. The indoor source encodes warm then cold as 0.4 and 0.6. With the indoor entry reordered, the station computes (3 × 0.8 + 0.6) / 4 = 0.75. Both sensors receive rank zero and the station receives rank one. Reversing the order of the input batch preserves the delivery identifier.

![Reported probabilities after aligning the labels of both input vectors to cold and warm. The bottom row shows the receiving station's 3:1 linear mixture.](figures/label-alignment.png)

Under the explicitly different interpretation of these numbers as likelihoods, a uniform prior gives unnormalized masses of 0.24 and 0.04. Normalization yields 6/7 and 1/7. Relabeling both messages with a shared evidence identifier causes the Bayesian reduction to fail. Removing the declared reorder fails at topology compilation, before either numerical result can be produced.

The two-agent ownership fixture identifies Alice's action as `v:u_a` and Bob's observation as `v:o_b`. Rebinding Alice's output to Bob's `v:u_b` fails during compilation. The evidence records the ownership projection, exact delivery ID and all three refusal messages.

## Delivery identity across an eight-destination broadcast

On Linux and CPython 3.14.10, routing one scalar message to eight independent destinations produced identical deliveries in eight individual CLI calls and in one batch call. The packaged benchmark ran outside the checkout against the installed wheel on a shared host. Across three alternating-order trials, the median elapsed times were 2,058.993 ms and 338.167 ms, respectively. These measurements include interpreter startup, topology validation and JSON handling. The fixture uses one source and a small payload. Timing on a busy host or a network with substantial reducer work may differ. Reproduce with `python scripts/measure_batch.py` and an installed router on PATH. The companion measurement file `docs/manuscript/batch-measurement.json` identifies the topology digest, ordered delivery ID checksum, process counts and runtime version.


## A shared beacon source across two reader commits

Both the released v6.0.0 reader and the pre-release 2026.12.12 reader at commit `52872d0d0837` classified the same 1,320-byte beacon model as compliant. They recovered the same two-state matrix, whose detection probabilities are 0.2 for the quiet state and 0.8 for the ringing state, and the same uniform prior. The retained records differed in the producer identity and extraction version. Binding the exact record to a participant gave each interpretation its own topology digest. This comparison qualifies the tested source and executable profiles for this model.
