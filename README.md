# envdiff

Your `.env` and `.env.example` drift apart, and you find out when the app crashes. `envdiff` compares the keys of two dotenv files and exits non-zero if they differ, so you can catch it in CI or a pre-commit hook. No dependencies.

## Install

```
pip install git+https://github.com/flikzzio/envdiff
```

Run it once without installing:

```
uvx --from git+https://github.com/flikzzio/envdiff envdiff .env.example .env
```

Or just copy `envdiff.py`; it is a single file.

## Usage

```
envdiff .env.example .env
```

```
missing: DATABASE_URL
extra: OLD_API_KEY
```

- `missing`: key is in the first file but not the second.
- `extra`: key is only in the second file.
- `--empty`: also flag keys that have a value in the first file but are empty in the second.
- `--no-extra`: ignore keys that only exist in the second file.
- `-i GLOB`, `--ignore GLOB`: skip keys matching a glob such as `DEBUG_*`. Repeatable.

Exit codes: `0` identical keys, `1` differences found, `2` file error. Values are never printed, so it is safe for CI logs.

Lines that are not `KEY=VALUE` (and not blank or comments) are skipped with a warning on stderr that gives the file and line number. The line itself is not printed.

## pre-commit

```yaml
- repo: https://github.com/flikzzio/envdiff
  rev: v0.1.3
  hooks:
    - id: envdiff
      args: [.env.example, .env]
```

## Contributing

Issues and PRs welcome. Run the tests with `python -m unittest discover -s tests`.

## License

MIT
