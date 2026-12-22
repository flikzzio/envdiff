# envdiff

Catch missing and extra keys between `.env` files before your app does, without printing a single value.

[![CI](https://img.shields.io/github/actions/workflow/status/flikzzio/envdiff/ci.yml?branch=main&label=CI)](https://github.com/flikzzio/envdiff/actions/workflows/ci.yml)
[![Latest release](https://img.shields.io/github/v/release/flikzzio/envdiff)](https://github.com/flikzzio/envdiff/releases/latest)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)](https://github.com/flikzzio/envdiff/blob/main/pyproject.toml)
[![MIT License](https://img.shields.io/badge/license-MIT-green)](https://github.com/flikzzio/envdiff/blob/main/LICENSE)

![Terminal demo: envdiff reports a missing and an extra key and exits 1, then exits 0 once the keys are fixed](https://raw.githubusercontent.com/flikzzio/envdiff/v0.2.2/assets/demo.svg)

A single Python file with no dependencies.

## Quick Start

Run it once without installing:

```sh
uvx --from envdiff-keys envdiff .env.example .env
```

Install it (the PyPI package is `envdiff-keys`; the command is `envdiff`):

```sh
pip install envdiff-keys
envdiff .env.example .env
```

Or drop the single file into your project:

```sh
curl -O https://raw.githubusercontent.com/flikzzio/envdiff/v0.2.2/envdiff.py
python envdiff.py .env.example .env
```

## Options

```
envdiff [options] BASE OTHER
```

`BASE` is the reference file, such as `.env.example`. `OTHER` is the file to check. Either one, but not both, can be `-` to read from stdin, so decrypted or historical secrets never have to be written to disk:

```sh
git show main:.env.example | envdiff - .env
```

| Option | Effect |
| --- | --- |
| `--empty` | Also flag keys that are non-empty in `BASE` and empty in `OTHER`. Keys that are empty in both are not flagged. |
| `--unchanged` | Also flag keys whose non-empty value is identical in both, such as a forgotten `API_KEY=changeme`. Use `-i` for defaults that are meant to match. |
| `--no-extra` | Ignore keys that only exist in `OTHER`. |
| `-i GLOB`, `--ignore GLOB` | Skip keys matching a glob such as `DEBUG_*`. Repeatable. |
| `--strict` | Exit `1` if there are any warnings, including duplicate keys. |
| `--format FORMAT` | `text` (default), `json`, or `github`. |
| `-q`, `--quiet` | Print no findings; use the exit code. Warnings and errors still go to stderr. |
| `--version` | Print the version and exit. |

| Output | Meaning |
| --- | --- |
| `missing: KEY` | In `BASE` but not in `OTHER`. |
| `extra: KEY` | Only in `OTHER`. |
| `empty: KEY` | Non-empty in `BASE` but empty in `OTHER` (with `--empty`). |
| `unchanged: KEY` | Same non-empty value in both (with `--unchanged`). |

`--format json` prints one object of key names. `unchanged` is included only with `--unchanged`:

```json
{"missing": ["API_KEY"], "extra": [], "empty": []}
```

`--format github` prints GitHub Actions error annotations. A `missing` key points to its line in `BASE`; other findings point to their line in `OTHER`. Findings for stdin have no file or line.

```
::error file=.env.example,line=3::missing: API_KEY
```

| Exit code | Meaning |
| --- | --- |
| `0` | No differences found. |
| `1` | Differences found, or warnings with `--strict`. |
| `2` | File could not be read, or invalid arguments. |

Warnings go to stderr with the file and line number, never the line or its value:

- A line that is not `KEY=VALUE`, blank, or a comment is skipped.
- A key that appears twice in one file is reported; the later one wins.
- A quote that is never closed is reported, and the rest of that file is not parsed.
- Text after the closing quote of a multiline value is reported, as it usually means a quote is missing.

## Parsing rules

- Keys match `[A-Za-z_][A-Za-z0-9_.-]*`, optionally after `export`.
- A value that starts with `"` or `'` runs to the matching quote and may span lines.
- In double quotes, `\"` is a quote and `\\` is a backslash. Other backslashes are kept as written.
- Single-quoted values are literal, with no escapes.
- In an unquoted value, a `#` at the start or after whitespace begins a comment.

## CI and pre-commit

In a GitHub Actions job, compare two committed files (here `.env.ci` stands for your CI config):

```yaml
- run: pip install git+https://github.com/flikzzio/envdiff@v0.2.2
- run: envdiff .env.example .env.ci
```

As a [pre-commit](https://pre-commit.com) hook:

```yaml
- repo: https://github.com/flikzzio/envdiff
  rev: v0.2.2
  hooks:
    - id: envdiff
      args: [.env.example, .env]
```

The hook runs when a committed change touches a file whose name starts with `.env`. If `.env` is gitignored and does not exist, as in a fresh clone or in CI, the example above exits `2` and fails the hook. Create `.env` first, or compare two committed files such as `[.env.example, .env.ci]`.

## Why not `diff`?

- **Secrets:** `diff` prints whole lines, values included. `envdiff` prints only key names, so its output can go in CI logs.
- **Noise:** `diff` reports changed comments, reordered lines, and different values. `envdiff` compares keys.
- **Exit codes:** `diff` exits 1 for any textual change. `envdiff` exits 1 only when the check you asked for fails.

## Contributing

Issues and pull requests are welcome. Run the tests with:

```sh
python -m unittest discover -s tests
```

## License

[MIT](https://github.com/flikzzio/envdiff/blob/main/LICENSE)
