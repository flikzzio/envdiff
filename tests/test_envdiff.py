import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import envdiff


class ParseTests(unittest.TestCase):
    def test_basic(self):
        env = envdiff.parse("A=1\n# c\nexport B = two\n\nC=\n")
        self.assertEqual(env, {"A": "1", "B": "two", "C": ""})

    def test_quotes_and_comments(self):
        env = envdiff.parse('A="x # y"\nB=v # note\nC=\'q\'\n')
        self.assertEqual(env, {"A": "x # y", "B": "v", "C": "q"})


class FixTests(unittest.TestCase):
    def test_hash_value_is_comment(self):
        self.assertEqual(envdiff.parse("KEY= # comment\nB=#x\nC=a#b\n"), {"KEY": "", "B": "", "C": "a#b"})


class DiffTests(unittest.TestCase):
    def test_diff(self):
        a = {"A": "1", "B": "2", "C": "3"}
        b = {"A": "1", "C": "", "D": "4"}
        self.assertEqual(envdiff.diff(a, b), (["B"], ["D"], []))
        self.assertEqual(envdiff.diff(a, b, True), (["B"], ["D"], ["C"]))


class CliTests(unittest.TestCase):
    def run_cli(self, base, other, *flags, enc="utf-8"):
        with tempfile.TemporaryDirectory() as d:
            pa, pb = os.path.join(d, "a"), os.path.join(d, "b")
            for p, t in ((pa, base), (pb, other)):
                with open(p, "w", encoding=enc) as f:
                    f.write(t)
            return envdiff.main([pa, pb, *flags])

    def test_bom(self):
        self.assertEqual(self.run_cli("A=1\n", "A=1\n", enc="utf-8-sig"), 0)

    def test_ignore(self):
        self.assertEqual(self.run_cli("A=1\nDEBUG_X=1\n", "A=1\nTMP_Y=2\n"), 1)
        self.assertEqual(self.run_cli("A=1\nDEBUG_X=1\n", "A=1\nTMP_Y=2\n", "-i", "DEBUG_*", "--ignore", "TMP_*"), 0)

    def test_exit_codes(self):
        self.assertEqual(self.run_cli("A=1\n", "A=2\n"), 0)
        self.assertEqual(self.run_cli("A=1\nB=1\n", "A=1\n"), 1)
        self.assertEqual(self.run_cli("A=1\n", "A=1\nB=1\n", "--no-extra"), 0)
        self.assertEqual(envdiff.main(["nope1", "nope2"]), 2)

    def test_undecodable_file_is_error(self):
        self.assertEqual(self.run_cli("A=\xe9\n", "A=1\n", enc="latin-1"), 2)


if __name__ == "__main__":
    unittest.main()
