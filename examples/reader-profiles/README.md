# Reader qualification on a common scientific model

The beacon microphone models a noisy binary observation of a quiet or ringing state. The original source and historical record are reproduced from the Institute's Apache-2.0 Orchestrate beacon fixture. All three readers saw the same 1,320 source bytes. The model source SHA-256 is `5ba7e8f429d65268b612d384ccb251daccad8c45d390033af205a4f171f739eb`. [Orchestrate beacon fixture](https://github.com/ActiveInferenceInstitute/gnn-orchestrate/tree/febf9073cfbd5c6d785d7541f825ed6be023da0f/examples/acceptance/models)

| Reader profile | Exact Git commit | Record |
| --- | --- | --- |
| Released v6.0.0 | `574a43ed25670d52e1e6c0a8418ab25cb2f47041` | [Original record](beacon-v6.record.json) |
| Pre-release source with package version 2026.12.12 | `52872d0d083730a2497264a4e739cd2d80c783ee` | [VCS-generated candidate record](beacon-calver-candidate.record.json) |
| Accepted Core main with package version 2026.12.12 | `2bb42d5b8acc5ccb20709aa83c9f7832933bbfd5` | [VCS-generated accepted record](beacon-calver-accepted.record.json) |

The pre-release commit has Git tree `5d23c3cd785371e4308ecd6c13546d2c0e29b248`. The accepted merge commit has Git tree `d2e1c24bfdf86802c669016c07f37434e4cd7c0b`. Both installed CalVer readers recorded the public HTTPS repository, `git`, and their full SHA in `requested_revision` and `commit_id` in PEP 610 metadata. Each CalVer record requires its own qualified SHA. Older v6 packages can retain a null source revision. [Pre-release Core commit](https://github.com/ActiveInferenceInstitute/Generalized_Notation_Notation/commit/52872d0d083730a2497264a4e739cd2d80c783ee) · [Accepted Core merge](https://github.com/ActiveInferenceInstitute/Generalized_Notation_Notation/commit/2bb42d5b8acc5ccb20709aa83c9f7832933bbfd5)

## Reproduce the accepted Core record

Use a separate CPython 3.14 environment for the upstream reader. Run these commands from the router checkout. The core's declared Python support applies to the reader environment, and the router itself runs on Python 3.14 and 3.15.

```sh
uv venv --python 3.14 .reader-venv
uv pip install --python .reader-venv/bin/python \
  'generalized-notation-notation @ git+https://github.com/ActiveInferenceInstitute/Generalized_Notation_Notation.git@2bb42d5b8acc5ccb20709aa83c9f7832933bbfd5'
.reader-venv/bin/python -m gnn.model_record examples/reader-profiles/beacon.gnn.md --compact \
  --expected-version 2026.12.12 --expected-commit 2bb42d5b8acc5ccb20709aa83c9f7832933bbfd5 \
  > /tmp/beacon-calver-accepted.json
cmp examples/reader-profiles/beacon-calver-accepted.record.json /tmp/beacon-calver-accepted.json
GNN_ROUTER_READER="$PWD/.reader-venv/bin/python" gnn-router describe-model examples/reader-profiles/beacon.gnn.md
```

The records retain their producer and extraction versions. For this source, all three readers agree on A, B, C and D, dimensions, typecheck and compliance. Binding the full record gives each reader profile a different topology digest.
