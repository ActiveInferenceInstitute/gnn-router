# Reader qualification on a common scientific model

The beacon microphone models a noisy binary observation of a quiet or ringing state. The original source and historical record are reproduced from the Institute's Apache-2.0 Orchestrate beacon fixture. All six readers saw the same 1,320 source bytes. The model source SHA-256 is `5ba7e8f429d65268b612d384ccb251daccad8c45d390033af205a4f171f739eb`. [Orchestrate beacon fixture](https://github.com/ActiveInferenceInstitute/gnn-orchestrate/tree/febf9073cfbd5c6d785d7541f825ed6be023da0f/examples/acceptance/models)

| Reader profile | Exact Git commit | Record |
| --- | --- | --- |
| Released v6.0.0 | `574a43ed25670d52e1e6c0a8418ab25cb2f47041` | [Original record](beacon-v6.record.json) |
| Pre-release source with package version 2026.12.12 | `52872d0d083730a2497264a4e739cd2d80c783ee` | [VCS-generated candidate record](beacon-calver-candidate.record.json) |
| Accepted Core main with package version 2026.12.12 | `2bb42d5b8acc5ccb20709aa83c9f7832933bbfd5` | [VCS-generated accepted record](beacon-calver-accepted.record.json) |
| December 15 Core main with package version 2026.12.12 | `65363ceda82a1ee5e048e307bef96078de625829` | [VCS-generated December 15 record](beacon-calver-dec15.record.json) |
| Sensing revision with package version 2026.12.12 | `7a50479c0f899f95022b224432092f01a789c354` | [VCS-generated sensing record](beacon-calver-sensing.record.json) |
| Matrix revision with package version 2026.12.12 | `736e74491ccecaa41101e4b117582be36122f09c` | [VCS-generated matrix record](beacon-calver-matrix.record.json) |

The table retains the historical commits named by the records. After the Core repository's public history was rewritten on 24 December 2026, each calendar-version record has a tree-identical current-main commit:

| Reader profile | Retained historical commit | Current-main twin |
| --- | --- | --- |
| Pre-release source | `52872d0d0837` | `cc496f92e2c8` |
| Accepted Core main | `2bb42d5b8acc` | `20989d4af4b5` |
| December 15 Core main | `65363ceda82a` | `91ef9f80b7ca` |
| Sensing revision | `7a50479c0f89` | `4d40f90bd995` |
| Matrix revision | `736e74491cce` | `d009331a0d40` |

The released v6.0.0 record similarly retains historical commit `574a43ed2567`, whose tree-identical current-main twin is `fe5f9cc0d717`.

The pre-release commit has Git tree `5d23c3cd785371e4308ecd6c13546d2c0e29b248`. The accepted merge commit has Git tree `d2e1c24bfdf86802c669016c07f37434e4cd7c0b`. All installed CalVer readers recorded the public HTTPS repository, `git`, and their full SHA in `requested_revision` and `commit_id` in PEP 610 metadata. Each CalVer record requires its own qualified SHA. Older v6 packages can retain a null source revision. [Pre-release Core commit](https://github.com/ActiveInferenceInstitute/Generalized_Notation_Notation/commit/52872d0d083730a2497264a4e739cd2d80c783ee) · [Accepted Core merge](https://github.com/ActiveInferenceInstitute/Generalized_Notation_Notation/commit/2bb42d5b8acc5ccb20709aa83c9f7832933bbfd5)

The December 15 commit has Git tree `c74b987ca5f98904cdaa232483272400445160be`. Generate its record using a VCS install of the exact commit from the public repository or a verified local copy. The December 15 regression checks the full record against the accepted Core record after substituting its reader identity. It also confirms that a missing or unrelated source revision is rejected. [December 15 Core merge](https://github.com/ActiveInferenceInstitute/Generalized_Notation_Notation/commit/65363ceda82a1ee5e048e307bef96078de625829)

The sensing revision has Git tree `39d2b63d967ab40d87bf7873be97f80b6e06a1ac`. The matrix revision has Git tree `9b7cb821286def8c94e190b29435a24e729ce2e5`. Reproduce each additional qualification by substituting the matching commit in both commands below and comparing the compact record with the corresponding fixture. The regression test compares the parsed JSON.

## Reproduce the accepted Core record

Use a separate CPython 3.14 environment for the upstream reader. Run these commands from the router checkout. The core's declared Python support applies to the reader environment, and the router itself runs on Python 3.14 and 3.15. The command below installs the retained historical commit. The tree-identical current-main twin may be installed instead (for example `20989d4af4b5` for the accepted Core record); a record generated from that twin names the twin in its reader identity, while the retained fixture names the historical commit.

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

The records retain their producer and extraction versions. For this source, all six readers agree on A, B, C and D, dimensions, typecheck and compliance. Binding the full record gives each reader profile a different topology digest.
