# What a routing receipt establishes and how to reproduce it

The fixtures check algebraic results, validation decisions and ordering on explicit examples. They do not measure biological realism, sensor calibration, throughput or the independence of observations. Correctness of a semantic label or unit conversion ultimately depends on the supplied model. A valid ownership projection also depends on the identity of its upstream producer.

The router accepts complete batches supplied by its caller. The coordinator is responsible for deciding when a batch is ready and for recording external calls. Canonical delivery identity assumes deterministic plugins and the same wire protocol and numeric serialization. Preserve source records, topology, envelopes and plugin versions for replay. Run the repository's measurement command and compare its JSON with the retained evidence before interpreting a regenerated figure.

## What if the two sensors share noise?

The reported product treats the two observed readings as conditionally independent. We can quantify the cost of dropping that assumption. For this calculation interpret each entry as a probability of a particular binary reading given the state. This is stronger than treating the two vectors as arbitrary likelihoods up to scale.

Let $j_s$ be the probability of both readings given state $s$, and let $a_s,b_s$ be the two individual probabilities. The four cells of a conditional joint distribution have masses

$$
j_s,\quad a_s-j_s,\quad b_s-j_s,\quad 1-a_s-b_s+j_s.
$$ {#eq:correlated-sensor-joint}

Nonnegativity of the four cells in [@eq:correlated-sensor-joint] gives $\max(0,a_s+b_s-1)\leq j_s\leq\min(a_s,b_s)$. These bounds are sharp because the displayed cells construct a joint distribution for every value in the interval. For cold we get $[0.4,0.6]$ and for warm $[0,0.2]$. With equal prior mass, the posterior $j_{\mathrm{cold}}/(j_{\mathrm{cold}}+j_{\mathrm{warm}})$ therefore ranges from $2/3$ to $1$. The independent model picks the single point $0.48/(0.48+0.08)=6/7$.

This interval is an identification result for the stated marginals. It is unrelated to sampling error or confidence levels. Distinct evidence identifiers can prevent duplicate deliveries while leaving the joint noise law unidentified. Sensor fusion meets the same difficulty when the correlation between two estimates is unknown. Covariance intersection answers it for means and covariances with a combination that stays consistent whatever the correlation [@julier1997].

# Conclusion

A numeric array does not say which state each entry describes, which evidence produced it or whose action it is. In the two-sensor example those facts decide the result. Aligned estimates pooled at 3:1 give 0.75. The same numbers read as independent likelihoods give 6/7. Without independence every value from 2/3 to 1 is possible. The router makes these choices explicit at the receiving port and refuses a message that contradicts them. It cannot verify that a label or a claim of independence is true. That part of the argument stays with the modeler.

# Availability

The router, the fixtures, the retained measurements and the figure sources are in the [public repository](https://github.com/ActiveInferenceInstitute/gnn-router). Version 2026.12.16 is archived on Zenodo [@gnnrouter]. The coordinator that calls the router across logical time has its own archive [@gnnorchestrate]. The repository, including this text and its figures, is available under the Apache License 2.0.

## Authorship and AI assistance

Daniel Ari Friedman is the named author. AI tools, including Claude, assisted with numerical checks, literature search, figures and writing. This is a preprint. The computational checks do not constitute independent peer review.
