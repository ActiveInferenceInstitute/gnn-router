# Working on the router

Use `./run.sh` with Python 3.14 and 3.15 to check changes. Preserve the CLI exit status, single-JSON stdout and versioned schemas for compatible changes. Altering the meaning of a reducer, port, or delivery needs a compatibility fixture and a documented version decision. Keep GNN parsing in its separately installed upstream reader. Reducers and transforms should be deterministic and side-effect free.

The [GNN conformance guide](.github/GNN.md) identifies the scientific reader, pinned revision and local importer check.
