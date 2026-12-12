# Reader qualification on a common scientific model

The beacon microphone models a noisy binary observation of a quiet or ringing state. The original source and historical record are reproduced from the Institute's Apache-2.0 [Orchestrate beacon fixture](https://github.com/ActiveInferenceInstitute/gnn-orchestrate/tree/febf9073cfbd5c6d785d7541f825ed6be023da0f/examples/acceptance/models). Both installed readers saw the same 1,320 source bytes. The model source SHA-256 is `5ba7e8f429d65268b612d384ccb251daccad8c45d390033af205a4f171f739eb`.

| Reader profile | Exact Git commit | Record |
| --- | --- | --- |
| Released v6.0.0 | `574a43ed25670d52e1e6c0a8418ab25cb2f47041` | [Original record](beacon-v6.record.json) |
| Pre-release source with package version 2026.12.12 | `52872d0d083730a2497264a4e739cd2d80c783ee` | [VCS-generated candidate record](beacon-calver-candidate.record.json) |

The second profile identifies [this public core commit](https://github.com/ActiveInferenceInstitute/Generalized_Notation_Notation/commit/52872d0d083730a2497264a4e739cd2d80c783ee), whose Git tree is `5d23c3cd785371e4308ecd6c13546d2c0e29b248`. It qualifies that pre-release source only. Its installed PEP 610 metadata records the public HTTPS repository, `git`, and the same full SHA in both `requested_revision` and `commit_id`. A later commit must pass qualification separately. Older v6 packages can retain a null source revision. A CalVer record must contain its qualified commit.

## Reproduce the candidate record

Use a separate CPython 3.14 environment for the upstream reader. Run these commands from the router checkout. The core's declared Python support applies to the reader environment, and the router itself runs on Python 3.14 and 3.15.

```sh
uv venv --python 3.14 .reader-venv
uv pip install --python .reader-venv/bin/python \
  'generalized-notation-notation @ git+https://github.com/ActiveInferenceInstitute/Generalized_Notation_Notation.git@52872d0d083730a2497264a4e739cd2d80c783ee'
.reader-venv/bin/python -m gnn.model_record examples/reader-profiles/beacon.gnn.md --compact \
  --expected-version 2026.12.12 --expected-commit 52872d0d083730a2497264a4e739cd2d80c783ee \
  > /tmp/beacon-calver-candidate.json
cmp examples/reader-profiles/beacon-calver-candidate.record.json /tmp/beacon-calver-candidate.json
GNN_ROUTER_READER="$PWD/.reader-venv/bin/python" gnn-router describe-model examples/reader-profiles/beacon.gnn.md
```

The records retain their producer and extraction versions. For this specific model, the two readers agree on all other fields including A, B, C and D, dimensions, typecheck and compliance. The topology digest still distinguishes the different reader records.
