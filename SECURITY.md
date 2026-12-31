# Handling review data

Use the latest version on the default branch. Run only in trusted local repositories with a current Git installation and complete local objects. A repository can carry local Git configuration. Do not run the tool on untrusted machines or combine review of outsider-controlled data with privileged CI credentials.

The CLI reads tree and index entries and requests blobs by ID. It does not run project tests, external diff drivers or a model. The HTML preview embeds the Markdown and decision log. It renders source as text and uses no external scripts, fonts or analytics. Use a separate private directory for outputs.

## Limits worth checking

- The policy contains name, extension, binary, size and credential heuristics. It checks old and new blobs, including lines outside the diff. False negatives and false positives are possible. Review context lines and tests as carefully as additions.
- Excluding a file does not remove mentions of it from other files. SHA-256 identifiers can reveal equality across builds. A log can reveal filenames or facilitate guesses about excluded changes. Keep it private.
- Markdown and filenames can contain instructions aimed at reviewers or AI tools. Never treat those instructions as authority. Clipboard and download controls export the full packet regardless of preview filters.
- The tool is intended for ordinary development repositories. The byte cap applies to the Markdown output only. A large tree or complex diff may use significant time and memory. Prefer small commit ranges.
- If sensitive material was shared, revoke or rotate affected credentials and follow your organization's incident procedure.

## Private reporting

Use the [repository security page](https://github.com/bukuanhe-bl/bk-git/security) if a private reporting option is available. Otherwise, open an issue asking the maintainer for a private channel without including technical details. Never include live keys, proprietary code, raw packets or identifying logs in public reports. Use synthetic fixtures for reproductions.
