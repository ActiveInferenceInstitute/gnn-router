# Upstream GNN conformance

Router accepts retained model records or invokes a qualified reader to parse operator-supplied GNN files. It carries the beacon acceptance specification and three immutable reader records.

The importer pin in `.github/gnn-pin.json` identifies Generalized Notation Notation v6.0.0 at `574a43ed25670d52e1e6c0a8418ab25cb2f47041`. From this repository, run the following command with the interpreter containing that upstream revision.

```sh
python -m gnn.importers check --repo . --require-pointer --typecheck --expected-tag v6.0.0 --expected-commit 574a43ed25670d52e1e6c0a8418ab25cb2f47041 --json
```

The two CalVer reader commits are qualified separately against the same beacon bytes. The fixture guide shows how to install the accepted Core main commit and reproduce its retained record. [Reader profiles and reproduction](../examples/reader-profiles/README.md)
