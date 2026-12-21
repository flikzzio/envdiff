# envdiff

Catch missing and extra keys between `.env` files before your app does, without printing a single value.

[![CI](https://img.shields.io/github/actions/workflow/status/flikzzio/envdiff/ci.yml?branch=main&label=CI)](https://github.com/flikzzio/envdiff/actions/workflows/ci.yml)
[![Latest release](https://img.shields.io/github/v/release/flikzzio/envdiff)](https://github.com/flikzzio/envdiff/releases/latest)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)](pyproject.toml)
[![MIT License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

![Terminal demo: envdiff reports a missing and an extra key and exits 1, then exits 0 once the keys are fixed](assets/demo.svg)

A single Python file with no dependencies.

## Quick Start

Run it once without installing:

```sh
uvx --from git+https://github.com/flikzzio/envdiff envdiff .env.example .env
```

Install it:

```sh
pip install git+https://github.com/flikzzio/envdiff
envdiff .env.example .env
```

Or drop the single file into your project:

```sh
curl -O https://raw.githubusercontent.com/flikzzio/envdiff/v0.1.3/envdiff.py
python envdiff.py .env.example .env
```

## Options

```
envdiff [options] BASE OTHER
```

`BASE` is the reference file, such as `.env.example`. `OTHER` is the file to check.

| Option | Effect |
| --- | --- |
| `--empty` | Also flag keys that have a value in `BASE` but are empty in `OTHER`. |
| `--no-extra` | Ignore keys that only exist in `OTHER`. |
| `-i GLOB`, `--ignore GLOB` | Skip keys matching a glob such as `DEBUG_*`. Repeatable. |
| `--version` | Print the version and exit. |

| Output | Meaning |
| --- | --- |
| `missing: KEY` | In `BASE` but not in `OTHER`. |
| `extra: KEY` | Only in `OTHER`. |
| `empty: KEY` | Empty in `OTHER` (with `--empty`). |

| Exit code | Meaning |
| --- | --- |
| `0` | No differences found. |
| `1` | Differences found. |
| `2` | File could not be read, or invalid arguments. |

Lines that are not `KEY=VALUE`, blank, or comments are skipped with a warning on stderr that gives the file and line number. The line itself is not printed.

## CI and pre-commit

In a GitHub Actions job, compare two committed files (here `.env.ci` stands for your CI config):

```yaml
- run: pip install git+https://github.com/flikzzio/envdiff@v0.1.3
- run: envdiff .env.example .env.ci
```

As a [pre-commit](https://pre-commit.com) hook:

```yaml
- repo: https://github.com/flikzzio/envdiff
  rev: v0.1.3
  hooks:
    - id: envdiff
      args: [.env.example, .env]
```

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

[MIT](LICENSE)
