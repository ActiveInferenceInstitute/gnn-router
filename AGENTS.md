# Working on the router

The [weighted exchange](README.md#try-a-weighted-belief-exchange-from-a-checkout)
checks both coordinate order and pooling. The [protocol](docs/protocol.md)
defines who may send each envelope and how the router selects its destinations.

## Qualify changes locally

Ordinary pull requests use the local gate on the exact candidate commit.
Include the commit SHA, Python versions and command results in the pull
request. Run from a Linux checkout with both interpreters. The script runs
unit tests, validates the thermometer topology and routes its messages.

```sh
PYTHON="$(uv python find 3.14)" ./run.sh
PYTHON="$(uv python find 3.15)" ./run.sh
```

- For CLI changes, preserve a single JSON result on successful stdout,
  diagnostics on stderr and the [documented exit behavior](docs/quickstart.md).
  Cover an empty delivery array and a rejected envelope separately.
- For a port, reducer or transform, add a [routing fixture](tests/test_router.py)
  with asymmetric values. Check label order, contributors, parent IDs and
  the delivery digest. Keep transforms deterministic and side-effect free.
  Document a version decision for any change in meaning.
- For a scheduling change, exercise [compiled ranks](tests/test_schedule.py)
  and [batch delivery](tests/test_batch.py). Check compatibility with the
  coordinator before changing serialization or ordering.
- Keep parsing in the separately installed GNN reader. The
  [importer check](.github/GNN.md) uses a tagged baseline. The
  [reader fixtures](examples/reader-profiles/README.md) distinguish
  candidate and accepted revisions even when version strings agree.
