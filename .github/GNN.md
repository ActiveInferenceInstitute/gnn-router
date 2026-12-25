# Upstream GNN conformance

Router accepts retained model records or invokes a qualified reader to parse operator-supplied GNN files. It carries the beacon acceptance specification and three immutable reader records.

The importer pin in `.github/gnn-pin.json` identifies Generalized Notation Notation v6.0.0 at `fe5f9cc0d717e71e3855e0029843da4cc98ef3d4`. From this repository, run the following command with the interpreter containing that upstream revision.

```sh
python -m gnn.importers check --repo . --require-pointer --typecheck --expected-tag v6.0.0 --expected-commit fe5f9cc0d717e71e3855e0029843da4cc98ef3d4 --json
```

The two CalVer reader commits are qualified separately against the same beacon bytes. The fixture guide shows how to install the accepted Core main commit and reproduce its retained record. [Reader profiles and reproduction](../examples/reader-profiles/README.md)
