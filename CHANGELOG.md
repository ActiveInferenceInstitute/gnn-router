# Changes

## Unreleased

## 2027.1.1

Calendar version bump aligning `pyproject.toml`, `__version__`, `CITATION.cff`, `uv.lock`, and `.github/calendar-release.json` (`v2027.01.01`).

- Accept both rewritten CalVer reader commits, keep plugin identity loading null when `RECORD` is absent, surface bounded upstream reader diagnostics, require delivery `input_digests` in the schema, reject non-finite payloads at the routing error boundary, and clarify the batch measurement vintage and `Topology` directory default.

## 2026.12.16

The [reader profiles](examples/reader-profiles/README.md) include the December 15, sensing and matrix revisions of Core. Receipt checks distinguish them by commit even when their reported package versions agree. Use the matching Orchestrate release when exercising the coordinated examples.

## 2026.12.12

A single router process can deliver multiple destination frontiers. The request and result bind each batch to one topology digest and one installed router and plugin identity. The existing per-destination interface, delivery IDs, and historical v6 model records remain compatible. The package now uses calendar versions.
