"""envdiff: compare keys between two .env files."""
import argparse
import fnmatch
import re
import sys

__version__ = "0.1.3"
LINE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_.-]*)\s*=\s*(.*)$")


def parse(text, source="<input>"):
    """Return {key: value} from dotenv text. Later duplicates win.

    A non-empty, non-comment line that is not KEY=VALUE is skipped with a
    warning on stderr naming the source and line number. The line content is
    not printed, because it may contain a secret.
    """
    env = {}
    for lineno, raw in enumerate(text.splitlines(), 1):
        m = LINE.match(raw)
        if not m:
            stripped = raw.strip()
            if stripped and not stripped.startswith("#"):
                print(f"envdiff: warning: {source}:{lineno}: skipped line that is not KEY=VALUE",
                      file=sys.stderr)
            continue
        key, val = m.group(1), m.group(2).strip()
        if val[:1] and val[0] in "\"'" and val.count(val[0]) >= 2:
            val = val[1:val.index(val[0], 1)]
        else:
            val = re.split(r"(?:^|\s)#", val, maxsplit=1)[0].strip()
        env[key] = val
    return env


def diff(a, b, check_empty=False):
    """Compare two env dicts. Returns (missing_in_b, extra_in_b, empty_in_b)."""
    missing = sorted(set(a) - set(b))
    extra = sorted(set(b) - set(a))
    empty = sorted(k for k in b if k in a and a[k] and not b[k]) if check_empty else []
    return missing, extra, empty


def main(argv=None):
    p = argparse.ArgumentParser(prog="envdiff", description="Compare keys between two .env files.")
    p.add_argument("base", help="reference file, e.g. .env.example")
    p.add_argument("other", help="file to check, e.g. .env")
    p.add_argument("--empty", action="store_true", help="also flag keys set in base but empty in other")
    p.add_argument("--no-extra", action="store_true", help="do not fail on keys only in other")
    p.add_argument("-i", "--ignore", action="append", default=[], metavar="GLOB",
                   help="ignore keys matching this glob (repeatable)")
    p.add_argument("--version", action="version", version=__version__)
    args = p.parse_args(argv)
    try:
        with open(args.base, encoding="utf-8-sig") as f:
            a = parse(f.read(), args.base)
        with open(args.other, encoding="utf-8-sig") as f:
            b = parse(f.read(), args.other)
    except (OSError, UnicodeDecodeError) as e:
        print(f"envdiff: {e}", file=sys.stderr)
        return 2
    keep = lambda k: not any(fnmatch.fnmatchcase(k, g) for g in args.ignore)
    a = {k: v for k, v in a.items() if keep(k)}
    b = {k: v for k, v in b.items() if keep(k)}
    missing, extra, empty = diff(a, b, args.empty)
    if args.no_extra:
        extra = []
    for label, keys in (("missing", missing), ("extra", extra), ("empty", empty)):
        for k in keys:
            print(f"{label}: {k}")
    return 1 if (missing or extra or empty) else 0


if __name__ == "__main__":
    sys.exit(main())
