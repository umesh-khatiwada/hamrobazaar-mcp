# Contributing

Thanks for helping improve hamrobazaar-mcp! Bug reports, fixes and new tools are all welcome.

## Setup

```bash
git clone https://github.com/umesh-khatiwada/hamrobazaar-mcp.git
cd hamrobazaar-mcp
uv sync
```

## Before opening a pull request

```bash
uv run pytest                                   # offline tests
uv run ruff check . && uv run ruff format .     # lint + format
uv run python tests/smoke.py                    # live test against hamrobazaar.com
```

- Keep the server **read-only and anonymous**: no login, posting, or messaging features.
- Be gentle with hamrobazaar.com: avoid adding tools that fire many requests per call.
- If you change parsing, add or update a case in `tests/test_offline.py`.
- Add a line to `CHANGELOG.md` under **Unreleased**.

## Releasing (maintainers)

1. Bump `version` in `pyproject.toml` and move the Unreleased notes in `CHANGELOG.md` under the new version.
2. Commit, then tag and push: `git tag v0.2.0 && git push origin v0.2.0`.
3. The **Release** workflow builds the package and publishes a GitHub Release with the files attached.

By contributing you agree to follow the [Code of Conduct](CODE_OF_CONDUCT.md).
