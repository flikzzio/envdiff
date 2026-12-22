import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import envdiff


class ParseTests(unittest.TestCase):
    def test_basic(self):
        env = envdiff.parse("A=1\n# c\nexport B = two\n\nC=\n")
        self.assertEqual(env, {"A": "1", "B": "two", "C": ""})

    def test_hyphenated_keys(self):
        env = envdiff.parse("my-key=1\nexport API-TOKEN=abc\nplain_key=2\n")
        self.assertEqual(env, {"my-key": "1", "API-TOKEN": "abc", "plain_key": "2"})

    def test_skipped_line_warns_with_location_and_no_content(self):
        text = "A=1\n\n# comment\nnot a key value\nB=2\n"
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            env = envdiff.parse(text, source="test.env")
        self.assertEqual(env, {"A": "1", "B": "2"})
        self.assertIn("test.env:4:", err.getvalue())
        self.assertNotIn("not a key value", err.getvalue())

    def test_blank_and_comment_lines_do_not_warn(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            envdiff.parse("\n   \n# only a comment\n  # indented comment\n")
        self.assertEqual(err.getvalue(), "")

    def test_invalid_key_start_warns(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            env = envdiff.parse("1BAD=x\nOK=y\n", source="x.env")
        self.assertEqual(env, {"OK": "y"})
        self.assertIn("x.env:1:", err.getvalue())

    def test_cli_warning_names_file_on_stderr(self):
        with tempfile.TemporaryDirectory() as d:
            pa, pb = os.path.join(d, "a.env"), os.path.join(d, "b.env")
            with open(pa, "w") as f:
                f.write("A=1\nthis is malformed\n")
            with open(pb, "w") as f:
                f.write("A=1\n")
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                code = envdiff.main([pa, pb])
        self.assertEqual(code, 0)
        self.assertIn("a.env:2:", err.getvalue())

    def test_quotes_and_comments(self):
        env = envdiff.parse('A="x # y"\nB=v # note\nC=\'q\'\n')
        self.assertEqual(env, {"A": "x # y", "B": "v", "C": "q"})


class FixTests(unittest.TestCase):
    def test_hash_value_is_comment(self):
        self.assertEqual(envdiff.parse("KEY= # comment\nB=#x\nC=a#b\n"), {"KEY": "", "B": "", "C": "a#b"})


class QuotingTests(unittest.TestCase):
    def parse(self, text):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            env = envdiff.parse(text, source="q.env")
        self.err = err.getvalue()
        return env

    def test_multiline_values(self):
        text = 'PEM="-----BEGIN-----\nabc=\n# not a comment\n-----END-----" # c\nJ=\'{\n"a": "b=c"\n}\'\nZ=1\n'
        self.assertEqual(self.parse(text), {
            "PEM": "-----BEGIN-----\nabc=\n# not a comment\n-----END-----",
            "J": '{\n"a": "b=c"\n}',
            "Z": "1",
        })
        self.assertEqual(self.err, "")

    def test_line_numbers_after_multiline_value(self):
        self.parse('A="1\n2\n3"\nbad\n')
        self.assertIn("q.env:4: skipped", self.err)

    def test_unclosed_quote(self):
        for quote in "\"'":
            with self.subTest(quote=quote):
                env = self.parse(f"A=1\nB={quote}oops\nC=2\n")
                self.assertEqual(list(env), ["A", "B"])
                self.assertIn("q.env:2: unclosed quote", self.err)
                self.assertNotIn("oops", self.err)

    def test_text_after_multiline_closing_quote_warns(self):
        self.parse('A="forgot\nB="x"\n')
        self.assertIn("q.env:2: unexpected text after closing quote", self.err)

    def test_escapes(self):
        env = self.parse('A="\\""\nB="a\\"b"\nC="x\\\\"\nD="a\\nb"\nE=\'a\\\'\n')
        self.assertEqual(env, {"A": '"', "B": 'a"b', "C": "x\\", "D": "a\\nb", "E": "a\\"})
        self.assertEqual(self.err, "")

    def test_unicode_separators_do_not_split_lines(self):
        env = self.parse("A=x\u2028y\nB=\"p\x85q\"\n")
        self.assertEqual(env, {"A": "x\u2028y", "B": "p\x85q"})
        self.assertEqual(self.err, "")

    def test_export_edge_cases(self):
        env = self.parse("export=1\nexportA=2\nexport\tB=3\n  export   C = \"4\"\n")
        self.assertEqual(env, {"export": "1", "exportA": "2", "B": "3", "C": "4"})
        self.assertEqual(self.parse("export =5\n"), {"export": "5"})
        self.assertEqual(self.parse("export D\n"), {})
        self.assertIn("q.env:1: skipped", self.err)

    def test_duplicate_keys_later_wins(self):
        self.assertEqual(self.parse("A=1\nA=2\n"), {"A": "2"})
        self.assertIn("q.env:2: duplicate key A", self.err)


class DiffTests(unittest.TestCase):
    def test_diff(self):
        a = {"A": "1", "B": "2", "C": "3"}
        b = {"A": "1", "C": "", "D": "4"}
        self.assertEqual(envdiff.diff(a, b), (["B"], ["D"], []))
        self.assertEqual(envdiff.diff(a, b, True), (["B"], ["D"], ["C"]))


class CliTests(unittest.TestCase):
    def run_main(self, argv, stdin=None):
        """Run the CLI, capturing output into self.out and self.err."""
        out, err = io.StringIO(), io.StringIO()
        patch = contextlib.nullcontext()
        if stdin is not None:
            patch = mock.patch("sys.stdin", io.TextIOWrapper(io.BytesIO(stdin)))
        with patch, contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = envdiff.main(argv)
            except SystemExit as e:
                code = e.code
        self.out, self.err = out.getvalue(), err.getvalue()
        return code

    def run_cli(self, base, other, *flags, enc="utf-8"):
        with tempfile.TemporaryDirectory() as d:
            self.pa, self.pb = os.path.join(d, "a"), os.path.join(d, "b")
            for p, t in ((self.pa, base), (self.pb, other)):
                with open(p, "w", encoding=enc, newline="") as f:
                    f.write(t)
            return self.run_main([self.pa, self.pb, *flags])

    def lines(self):
        return self.out.splitlines()

    def test_bom(self):
        self.assertEqual(self.run_cli("A=1\n", "A=1\n", enc="utf-8-sig"), 0)

    def test_ignore(self):
        self.assertEqual(self.run_cli("A=1\nDEBUG_X=1\n", "A=1\nTMP_Y=2\n"), 1)
        self.assertEqual(self.run_cli("A=1\nDEBUG_X=1\n", "A=1\nTMP_Y=2\n", "-i", "DEBUG_*", "--ignore", "TMP_*"), 0)

    def test_exit_codes(self):
        self.assertEqual(self.run_cli("A=1\n", "A=2\n"), 0)
        self.assertEqual(self.run_cli("A=1\nB=1\n", "A=1\n"), 1)
        self.assertEqual(self.run_cli("A=1\n", "A=1\nB=1\n", "--no-extra"), 0)
        self.assertEqual(self.run_main(["nope1", "nope2"]), 2)
        self.assertEqual(self.lines(), [])
        self.assertIn("nope1", self.err)

    def test_default_text_output(self):
        self.assertEqual(self.run_cli("A=1\nB=1\n", "A=1\nC=1\n"), 1)
        self.assertEqual(self.lines(), ["missing: B", "extra: C"])

    def test_empty(self):
        base, other = "A=1\nB=\nC=1\n", "A=\nB=\nC=1\nD=\n"
        self.assertEqual(self.run_cli(base, other, "--empty"), 1)
        self.assertEqual(self.lines(), ["extra: D", "empty: A"])
        self.assertEqual(self.run_cli(base, other, "--empty", "--no-extra"), 1)
        self.assertEqual(self.lines(), ["empty: A"])

    def test_escaped_quote_is_not_empty(self):
        self.assertEqual(self.run_cli('KEY=x\n', 'KEY="\\""\n', "--empty"), 0)
        self.assertEqual(self.lines(), [])

    def test_version(self):
        self.assertEqual(self.run_main(["--version"]), 0)
        self.assertEqual(self.lines(), [envdiff.__version__])

    def test_crlf(self):
        other = 'A=1\r\nB="x\r\ny"\r\nC=\r\n'
        self.assertEqual(self.run_cli("A=1\nB=1\nC=1\n", other, "--empty"), 1)
        self.assertEqual(self.lines(), ["empty: C"])
        self.assertEqual(self.err, "")

    def test_stdin(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "a")
            with open(path, "w") as f:
                f.write("A=1\nB=1\n")
            self.assertEqual(self.run_main([path, "-"], stdin=b"\xef\xbb\xbfA=1\r\n"), 1)
            self.assertEqual(self.lines(), ["missing: B"])
            self.assertEqual(self.run_main(["-", path], stdin=b"A=1\n"), 1)
            self.assertEqual(self.lines(), ["extra: B"])
            self.assertEqual(self.run_main([path, "-"], stdin=b"A=\xe9\n"), 2)
            self.assertIn("<stdin>: not valid UTF-8", self.err)

    def test_stdin_for_both_is_error(self):
        self.assertEqual(self.run_main(["-", "-"], stdin=b"A=1\n"), 2)
        self.assertEqual(self.lines(), [])

    def test_duplicate_keys(self):
        other = "A=1\nB=1\nA=\n"
        self.assertEqual(self.run_cli("A=1\nB=1\n", other), 0)
        self.assertIn(f"{self.pb}:3: duplicate key A", self.err)
        self.assertEqual(self.run_cli("A=1\nB=1\n", other, "--empty"), 1)
        self.assertEqual(self.lines(), ["empty: A"])

    def test_strict(self):
        for other in ("A=1\nA=1\n", "A=1\nbad line\n", 'A="1\n'):
            with self.subTest(other=other):
                self.assertEqual(self.run_cli("A=1\n", other), 0)
                self.assertEqual(self.run_cli("A=1\n", other, "--strict"), 1)
        self.assertEqual(self.run_cli("A=1\n", "A=1\n", "--strict"), 0)

    def test_json_format(self):
        self.assertEqual(self.run_cli("A=1\nB=1\n", "A=\nC=1\n", "--format", "json"), 1)
        self.assertEqual(json.loads(self.out), {"missing": ["B"], "extra": ["C"], "empty": []})
        self.assertEqual(self.run_cli("A=1\n", "A=1\n", "--format", "json", "--unchanged"), 1)
        self.assertEqual(json.loads(self.out),
                         {"missing": [], "extra": [], "empty": [], "unchanged": ["A"]})

    def test_github_format(self):
        self.assertEqual(self.run_cli("X=1\nB=1\n", "X=\n\nC=1\n", "--empty", "--format", "github"), 1)
        a, b = (p.replace("\\", "/").replace(":", "%3A") for p in (self.pa, self.pb))
        self.assertEqual(self.lines(), [
            f"::error file={a},line=2::missing: B",
            f"::error file={b},line=3::extra: C",
            f"::error file={b},line=1::empty: X",
        ])

    def test_github_format_stdin_has_no_file(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "a")
            with open(path, "w") as f:
                f.write("A=1\n")
            self.run_main([path, "-", "--format", "github"], stdin=b"A=1\nB=1\n")
        self.assertEqual(self.lines(), ["::error::extra: B"])

    def test_quiet(self):
        for fmt in ("text", "json", "github"):
            with self.subTest(fmt=fmt):
                self.assertEqual(self.run_cli("A=1\n", "B=1\n", "-q", "--format", fmt), 1)
                self.assertEqual(self.out, "")
        self.assertEqual(self.run_cli("A=1\n", "A=1\n", "--quiet"), 0)

    def test_unchanged(self):
        base = "KEY=changeme\nE=\nD=1\n"
        other = "KEY='changeme'\nE=\nD=2\n"
        self.assertEqual(self.run_cli(base, other), 0)
        self.assertEqual(self.run_cli(base, other, "--unchanged"), 1)
        self.assertEqual(self.lines(), ["unchanged: KEY"])
        self.assertEqual(self.run_cli(base, other, "--unchanged", "-i", "KEY"), 0)

    def test_undecodable_file_is_error(self):
        self.assertEqual(self.run_cli("A=\xe9\n", "A=1\n", enc="latin-1"), 2)
        self.assertIn("not valid UTF-8", self.err)
        self.assertNotIn("0xe9", self.err)

    def test_secrets_never_printed(self):
        s = "s3cr3t"
        base = f"A={s}\nB={s}\nSAME={s}\n"
        others = [
            f"A=\nSAME={s}\nA={s}\nEXTRA={s}\n",
            f"{s} is not a pair\n1BAD={s}\nbad key={s}\n",
            f'1BAD="x\n{s}=\n"\nA="{s}\n{s}=" {s}\n',
            f"A='{s}\n{s}=\n",
            f'A="{s}\\"\n{s}=\n',
            f"A={s}\xe9\n",
        ]
        for other in others:
            for fmt in ("text", "json", "github"):
                with self.subTest(other=other, fmt=fmt):
                    self.run_cli(base, other, "--empty", "--unchanged", "--strict",
                                 "--format", fmt, enc="latin-1")
                    self.assertNotIn(s, self.out + self.err)


if __name__ == "__main__":
    unittest.main()
