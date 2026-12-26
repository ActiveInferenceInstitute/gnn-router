# Routing evidence between Generalized Notation Notation model instances

**Preprint** · [DOI 10.5281/zenodo.25644677](https://doi.org/10.5281/zenodo.25644677)

This methods report evaluates port alignment, evidence reduction and ownership on small inspectable fixtures. Read the [abstract](00_abstract.md), [problem](01_problem.md), [methods](02_methods.md), [results](03_results.md) and [limitations](04_limitations.md). The [reproduction guide](../reproduction.md) regenerates the measurements.

[Read the five visual pages](../graphical-abstracts.md) · [Configuration](config.yaml) · [References](references.bib)

## Chapters

[Abstract](00_abstract.md) · [What must survive a boundary between two model instances?](01_problem.md) · [Compile endpoint contracts and reduce a complete batch](02_methods.md) · [Label order, evidence interpretation and ownership change the outcome](03_results.md) · [What a routing receipt establishes and how to reproduce it](04_limitations.md)

## Publication

From this repository use a checkout of [GNN core at 2a464a6c](https://github.com/ActiveInferenceInstitute/Generalized_Notation_Notation/tree/2a464a6c794cbd923497dcdfbdb3263a9961ea11) as `CORE`. The [build guide](https://github.com/ActiveInferenceInstitute/Generalized_Notation_Notation/blob/2a464a6c794cbd923497dcdfbdb3263a9961ea11/docs/development/research_papers.md#native-pdf-and-offline-html) covers the required fonts, Pandoc, librsvg, XeLaTeX and the locked [docxology/template checkout](https://github.com/docxology/template/tree/c8f4a979978f103d7ab4631b6fc8a38dee36a34f). Export both `CORE` and `TEMPLATE_ROOT` as absolute paths.

Install the [equation tools](https://github.com/ActiveInferenceInstitute/Generalized_Notation_Notation/blob/2a464a6c794cbd923497dcdfbdb3263a9961ea11/docs/development/research_papers.md#number-the-same-equations-in-both-editions) once using the tested aii-publish revision in the guide. Set `AII_PUBLISH` to its absolute executable path. The builder checks that every labeled display has the same number in both editions. In `manifest.json`, `template.equation_pages` gives physical PDF pages including the cover.

```sh
export AII_PUBLISH="$HOME/gnn-equation-tools/.venv/bin/aii-publish"
PY="$TEMPLATE_ROOT/.venv/bin/python"
PYTHONPATH="$CORE/scripts" "$PY" scripts/illustrate.py --check
"$PY" "$CORE/scripts/research_paper.py" check --repo .
"$PY" "$CORE/scripts/research_paper.py" build --repo . --out build/paper
```

Open `build/paper/paper.pdf` and `build/paper/index.html` offline. Verify the cover, the four captioned illustrations, contents and body in sequence in the PDF. The HTML includes the same five images. Compare the recorded inputs, template revision and output digests in `build/paper/manifest.json` when sharing the files.
