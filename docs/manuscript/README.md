# Routing evidence between Generalized Notation Notation model instances

This methods report evaluates port alignment, evidence reduction and ownership on small inspectable fixtures. Read the [abstract](00_abstract.md), [problem](01_problem.md), [methods](02_methods.md), [results](03_results.md) and [limitations](04_limitations.md). The [reproduction guide](../reproduction.md) regenerates the measurements.

From the checkout root, use the core GNN repository's paper tools on Linux. Set `CORE` to that checkout.

```sh
python "$CORE/scripts/research_paper.py" check --repo .
python "$CORE/scripts/research_paper.py" build --repo . --out build/paper
```

The output contains the PDF, offline HTML and a manifest of input and output digests. The [references](references.bib), [configuration](config.yaml) and [evidence](evidence.json) travel with the manuscript.
