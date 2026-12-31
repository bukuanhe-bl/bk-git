# Contributing

A small reproduction is valuable. For a missed test match, include the source and test filenames and explain how the pair is related. For a budget issue, include the limit, expected decision and observed decision. Use invented data. See [private reporting](SECURITY.md) for disclosures.

## Development loop

Use Python 3.10+ and Git 2.31+. No installation is needed for the core suite.

```sh
python -m unittest discover -s tests -v
python examples/demo.py
```

The optional browser check tests English desktop and Chinese mobile layouts, file filtering, switching languages, and exact Markdown download. In a disposable virtual environment:

```sh
python -m pip install playwright==1.62.0
python -m playwright install chromium
python tests/preview_smoke.py
```

Set `CHROMIUM_PATH` to a compatible existing browser executable to skip the browser download. The preview test loads generated files with networking disabled.

## Before sending a pull request

1. Explain the broken case and add a failing example or test before the fix. Keep tests independent of your actual repository history.
2. Keep runtime code standard-library only. Preserve deterministic ordering, output limits and omission accounting. Add synthetic before/after examples when changing filters.
3. Stage your changes and run `python -m bk_git --max-bytes 32000`. Review any omissions directly in Git. Do not attach your own packet to the PR if it contains private material.
4. Update both quick starts for user-visible changes. Regenerate example outputs if the format changes. Mention checks run and any known gaps.

The repository owner [@bukuanhe-bl](https://github.com/bukuanhe-bl) maintains the release branch and reviews changes. Contributions are distributed under the repository's MIT license.
