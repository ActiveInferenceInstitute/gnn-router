# Active Inference Skills for gnn-router

Use this portable bundle to choose a procedure and record what its result supports.

| Skill | Observable output | Role |
| --- | --- | --- |
| [Check GNN belief routing](aii-check-gnn-belief-routing/SKILL.md) | Independent aligned mixture and checked contributor IDs | Task skill |
| [Reproduce a research artifact](aii-reproduce-artifact/SKILL.md) | Artifact comparison and source-bound run record | Task skill |
| [Trace a research claim to its evidence](aii-trace-research-claim/SKILL.md) | Versioned source-to-claim evidence trail | Prerequisite |
| [Validate a GNN model](aii-validate-gnn/SKILL.md) | Strict parser and type-check diagnostics | Prerequisite |
| [Validate a GNN model record](aii-validate-gnn-model-record/SKILL.md) | JSON record or structured read error with the exact CLI exit status | Task skill |

## Choose a workflow

- [gnn-router-weighted-beliefs](https://github.com/ActiveInferenceInstitute/gnn-router/blob/41ac8f1b6983fbe1f797afee4d5c1bf0d4cac2d0/README.md) uses `local`. Catalogue status `pass`. Recorded run IDs `gnn-router-thermometer-controls`.
- [repo-1493329889](https://github.com/ActiveInferenceInstitute/gnn-router/blob/41ac8f1b6983fbe1f797afee4d5c1bf0d4cac2d0/docs/protocol.md) uses `unspecified runtime`. Catalogue status `reference`. Documentary route.

The source links identify reviewed procedures. Check the runtime, input and revision listed by the route before using a retained check as evidence. Record a new observation separately.

## Install or refresh

Use the [pinned Active Inference Skills source](https://github.com/ActiveInferenceInstitute/aii-active-inference-skills/tree/bf2042e70430b9ec5787559c7fca26b87d3c15aa) with Python 3.14 or 3.15. Set the source and destination to your checkouts. Review the dry run before installing in a project.

```sh
skills_source=/path/to/aii-active-inference-skills
project=/path/to/agent-project
test "$(git -C "$skills_source" rev-parse HEAD)" = "bf2042e70430b9ec5787559c7fca26b87d3c15aa" && \
PYTHONPATH="$skills_source/src" python3.14 -m aii_skills export \
  --target codex --out "$project" --repository ActiveInferenceInstitute/gnn-router --dry-run
```

For Claude Code use `--target claude`. For Markdown that can be read without agent discovery use `--target portable`. An existing managed installation can be upgraded after inspecting conflicts. A fresh export to an empty staging directory gives an independent copy for comparison.

The [selection receipt](repository-selection.json) records the host baseline, source revision, closure and route evidence. The [install manifest](.aii-skills-install.json) maps files to SHA-256 hashes. Each skill directory carries its own license and notices.
