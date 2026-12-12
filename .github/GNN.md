# Upstream GNN conformance

Router accepts retained model records or invokes the pinned reader to parse operator-supplied GNN files. It carries the beacon acceptance specification and two immutable reader records.

The canonical pin in `.github/gnn-pin.json` identifies Generalized Notation Notation v6.0.0 at `574a43ed25670d52e1e6c0a8418ab25cb2f47041`. The additional pre-release source profile is documented in the [compatibility fixture](../examples/reader-profiles/README.md). From this repository, run the following command with the interpreter containing that upstream revision.

```sh
python -m gnn.importers check --repo . --require-pointer --typecheck --expected-tag v6.0.0 --expected-commit 574a43ed25670d52e1e6c0a8418ab25cb2f47041 --json
```
