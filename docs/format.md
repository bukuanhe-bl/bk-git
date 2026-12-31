# Packet and decision log

This describes bk-git 0.1.0. [Review the example diff](example.md) and [its JSON](example.json) side by side. The demo script rebuilds both in an isolated directory.

## What the change ID binds

For each changed Git path, ordered by raw path bytes, hash the raw path and a NUL byte, followed by the before and after entries. An entry is the ASCII mode, one space, the object ID and NUL. An absent entry is a dash followed by NUL. The displayed digest is SHA-256. This includes the names and object identities of excluded changes in the digest input, even when their display names are hidden.

The ID identifies that set of changes. Two ranges with the same changes can share an ID. It excludes commit messages, timestamps, unchanged files, paths to working directories and CLI options. An unchanged test can change the Markdown without changing the ID. Use `--check` for the full Markdown comparison. A change in options that has no effect on the Markdown will still match. A different version or a different diff algorithm may produce different bytes.

## JSON schema 1

| Key | Meaning |
| --- | --- |
| `schema`, `version` | Integer log format and string tool version |
| `change_id` | Hex digest of the changed entries |
| `max_bytes`, `used_bytes` | Configured cap and actual UTF-8 Markdown length including summary |
| `omitted_changes` | Number of changed paths whose decision is not included. Unchanged test candidates do not contribute |
| `markdown_sha256` | SHA-256 of the exact Markdown output bytes |
| `files` | Decisions in selection order, including omitted paths and optional related tests |

Each row contains `path` (string or null), `kind` (add, delete, modify, test), `priority` (focus, change, name-match), `decision` and `section_bytes`. The latter includes Markdown formatting for included or over-budget sections. Other rows report zero because no section was built.

| Decision | Reason |
| --- | --- |
| included | A complete section fits |
| budget | Complete section exceeds the remaining space |
| unsafe-path | Non-UTF-8, ambiguous, control or overlong path |
| excluded | Explicit exclusion pattern |
| protected-path | Sensitive name, extension or path signal |
| generated | Generated directory, lockfile or minified asset |
| non-regular | Symlink, submodule or other non-file mode |
| binary | Non-UTF-8, NUL or disallowed control or format characters |
| large | More than 256 KiB or over 6,000 LF characters on one side |
| suspected-secret | Credential heuristic on either side |
| test-limit | More than 80 matching unchanged tests |

Consumers should tolerate new decision labels and treat unknown labels as omissions. Filtered or unsafe paths can be null. A byte budget limits the final Markdown, not CPU, repository size or report length.

## Example CI gate

Use this only on a trusted local checkout with both commits available. Pick an output directory outside the repository and do not automatically publish the files.

```sh
bk-git --base HEAD~1 --head HEAD --max-bytes 32000 --no-tests --fail-on-skip --report review.json -o review.md
```

Exit 3 means the reviewer needs to inspect the skipped changes locally. The report can explain why a lockfile or a large asset is missing. Never infer that every change is safe from a zero exit code.
