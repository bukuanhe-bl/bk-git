# Changelog

## 0.1.0

First implementation of local review packets.

- Compare the index with HEAD, including an unborn branch, or compare two committed snapshots.
- Select whole diffs in a bounded Markdown packet and record per-path decisions in JSON.
- Match optional companion tests by filename and check for stale packets by rebuilding them.
- Preview packets offline in English and Chinese. Inspect a [worked example](docs/example.md).
- Include a reproducible demo, local Git tests and a browser check.

Known limits include filename-only test matching, delete/add representation of renames and heuristic filtering. Read [the data-handling notes](SECURITY.md) before sharing a packet.
