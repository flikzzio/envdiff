"""envdiff: compare keys between two .env files."""
import argparse
import fnmatch
import json
import re
import sys

__version__ = "0.2.0"
ASSIGNMENT = re.compile(r"^\s*(?:export\s+)?([^=\s][^=]*?)\s*=\s*(.*)$")
KEY = re.compile(r"[A-Za-z_][A-Za-z0-9_.-]*")
# Matched against the whole text, so a quoted value may span several lines.
QUOTED = {
    '"': re.compile(r'"([^"\\]*(?:\\.[^"\\]*)*)"', re.DOTALL),
    "'": re.compile(r"'([^']*)'"),
}


def parse(text, source="<input>"):
    """Return {key: value} from dotenv text. Later duplicates win.

    Lines end at LF or CRLF. A value that starts with a quote runs to the
    matching quote, possibly lines later. Inside double quotes, \\" and \\\\ are
    unescaped and other backslashes are kept; single-quoted values are literal.
    An unquoted value ends at a # that starts it or follows whitespace.

    Problems are reported on stderr by source and line number, never with line
    content or values, because either may contain a secret.
    """
    return _parse(text, source)[0]


def _parse(text, source):
    """Like parse(), but return (env, {key: line number}, warning count)."""
    env, linenos, warnings = {}, {}, 0

    def warn(lineno, message):
        nonlocal warnings
        warnings += 1
        print(f"envdiff: warning: {source}:{lineno}: {message}", file=sys.stderr)

    text = text.replace("\r\n", "\n")
    pos, lineno = 0, 1
    while pos < len(text):
        end = text.find("\n", pos)
        end = len(text) if end < 0 else end
        line = text[pos:end]
        stripped = line.strip()
        m = None if stripped.startswith("#") else ASSIGNMENT.match(line)
        key = m.group(1) if m and KEY.fullmatch(m.group(1)) else None
        if stripped and not stripped.startswith("#") and not key:
            warn(lineno, "skipped line that is not KEY=VALUE")

        # Quoted blocks are consumed even after an invalid key, so that their
        # contents are never read (and printed) as key names.
        val = m.group(2).strip() if m else ""
        if val[:1] in QUOTED:
            start = pos + m.start(2)
            quoted = QUOTED[val[0]].match(text, start)
            if quoted:
                val = quoted.group(1)
                if text[start] == '"':
                    val = re.sub(r'\\(["\\])', r"\1", val)
                end = text.find("\n", quoted.end())
                end = len(text) if end < 0 else end
                tail = text[quoted.end():end].strip()
                if "\n" in quoted.group() and tail and not tail.startswith("#"):
                    last = lineno + quoted.group().count("\n")
                    warn(last, "unexpected text after closing quote")
            else:
                # Swallow the rest of the file: it may be part of a secret.
                warn(lineno, "unclosed quote; rest of file not parsed")
                val, end = text[start:], len(text)
        else:
            val = re.split(r"(?:^|\s)#", val, maxsplit=1)[0].strip()

        if key:
            if key in env:
                warn(lineno, f"duplicate key {key}")
            env[key], linenos[key] = val, lineno
        lineno += text.count("\n", pos, end) + 1
        pos = end + 1
    return env, linenos, warnings


def diff(a, b, check_empty=False):
    """Compare two env dicts. Returns (missing_in_b, extra_in_b, empty_in_b)."""
    missing = sorted(set(a) - set(b))
    extra = sorted(set(b) - set(a))
    empty = sorted(k for k in b if k in a and a[k] and not b[k]) if check_empty else []
    return missing, extra, empty


def _load(path):
    """Read and parse a file, or stdin if path is "-". See _parse()."""
    name = "<stdin>" if path == "-" else path
    try:
        if path == "-":
            text = sys.stdin.buffer.read().decode("utf-8-sig")
        else:
            with open(path, encoding="utf-8-sig") as f:
                text = f.read()
    except UnicodeDecodeError:
        # The exception text quotes a byte of the file, so replace it.
        raise ValueError(f"{name}: not valid UTF-8") from None
    return _parse(text, name)


def _annotation(label, key, path, lineno):
    """Format one finding as a GitHub Actions error annotation."""
    where = ""
    if path != "-":
        file = path.replace("\\", "/")
        for char, code in (("%", "%25"), ("\r", "%0D"), ("\n", "%0A"), (":", "%3A"), (",", "%2C")):
            file = file.replace(char, code)
        where = f" file={file},line={lineno}"
    return f"::error{where}::{label}: {key}"


def main(argv=None):
    p = argparse.ArgumentParser(prog="envdiff", description="Compare keys between two .env files.")
    p.add_argument("base", help="reference file, e.g. .env.example, or - for stdin")
    p.add_argument("other", help="file to check, e.g. .env, or - for stdin")
    p.add_argument("--empty", action="store_true", help="also flag keys set in base but empty in other")
    p.add_argument("--unchanged", action="store_true",
                   help="also flag keys with the same non-empty value in both files")
    p.add_argument("--no-extra", action="store_true", help="do not fail on keys only in other")
    p.add_argument("-i", "--ignore", action="append", default=[], metavar="GLOB",
                   help="ignore keys matching this glob (repeatable)")
    p.add_argument("--strict", action="store_true", help="exit 1 if there are any warnings")
    p.add_argument("--format", choices=("text", "json", "github"), default="text",
                   help="output format (default: text)")
    p.add_argument("-q", "--quiet", action="store_true", help="print no findings, only set the exit code")
    p.add_argument("--version", action="version", version=__version__)
    args = p.parse_args(argv)
    if args.base == args.other == "-":
        p.error("only one of base and other can be - (stdin)")
    try:
        a, a_lines, a_warnings = _load(args.base)
        b, b_lines, b_warnings = _load(args.other)
    except (OSError, ValueError) as e:
        print(f"envdiff: {e}", file=sys.stderr)
        return 2

    def ignored(key):
        return any(fnmatch.fnmatchcase(key, glob) for glob in args.ignore)

    a = {k: v for k, v in a.items() if not ignored(k)}
    b = {k: v for k, v in b.items() if not ignored(k)}
    missing, extra, empty = diff(a, b, args.empty)
    found = {"missing": missing, "extra": [] if args.no_extra else extra, "empty": empty}
    if args.unchanged:
        found["unchanged"] = sorted(k for k in b if b[k] and a.get(k) == b[k])

    if not args.quiet:
        if args.format == "json":
            print(json.dumps(found))
        else:
            for label, keys in found.items():
                for k in keys:
                    if args.format == "text":
                        print(f"{label}: {k}")
                    # A missing key has no line in other, so point at base.
                    elif label == "missing":
                        print(_annotation(label, k, args.base, a_lines[k]))
                    else:
                        print(_annotation(label, k, args.other, b_lines[k]))
    return 1 if any(found.values()) or (args.strict and (a_warnings or b_warnings)) else 0


if __name__ == "__main__":
    sys.exit(main())
