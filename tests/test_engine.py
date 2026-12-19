import unittest
from codelens.diff import parse, ReviewError
from codelens.review import review, markdown
from codelens.checks import scan, RULES


def findings(code, path="example.py"):
    lines = code.splitlines()
    patch = f"+++ b/{path}\n@@ -0,0 +1,{len(lines)} @@\n" + "".join("+" + s + "\n" for s in lines)
    return [f["rule"] for f in scan(parse(patch)[0])]


class EngineTests(unittest.TestCase):
    def test_sample(self):
        d = review()
        self.assertEqual((len(d["files"]), d["additions"], d["deletions"]), (3, 18, 1))
        self.assertEqual([(f["line"], f["rule"]) for f in d["findings"]],
                         [(15, "PY101"), (37, "PY103"), (23, "PY104"), (39, "PY105"), (8, "DBG01")])
        self.assertIn("src/pricing.py:15", markdown(d))

    def test_every_rule(self):
        snippets = [
            ("py", "def f(x={}): pass", "PY101"),
            ("py", "if x is 1000: pass", "PY102"),
            ("py", "try: f()\nexcept Exception: pass", "PY103"),
            ("py", "def f(xs, ys: list[int]):\n    for x in xs:\n        if x in ys: pass", "PY104"),
            ("py", "if None != x: pass", "PY105"),
            ("py", "def f(x): return x.sort()", "PY106"),
            ("js", 'if (x == "ok") {}', "JS101"),
            ("tsx", 'items.forEach(async item => load(item))', "JS102"),
            ("java", 'if (s == "test") {}', "JV101"),
            ("py", 'print("test")', "DBG01"),
        ]
        self.assertEqual({item[2] for item in snippets}, set(RULES))
        for ext, snippet, key in snippets:
            with self.subTest(key=key):
                self.assertEqual(findings(snippet, "app." + ext), [key])

    def test_non_matches(self):
        self.assertEqual(findings('def foo(x=None):\n    if x is None: x=[]\n    x.sort()'), [])
        self.assertEqual(findings('try: foo()\nexcept Exception: raise'), [])
        self.assertEqual(findings('if (x === "==") {} // console.log(x)', "app.js"), [])
        self.assertEqual(findings('if ("test".equals(s)) {}', "Test.java"), [])
        self.assertEqual(findings('def f(xs, ys: set):\n    for x in xs:\n        if x in ys: pass'), [])

    def test_partial_python(self):
        self.assertEqual(findings("except Exception:\n    pass"), ["PY103"])

    def test_multiple_hunks_and_removed_context(self):
        patch = """--- a/x.py
+++ b/x.py
@@ -2,2 +2,2 @@
 print(0)
-print(1)
+x = 3
@@ -40 +40,2 @@ code
 x = 4
+print(2)
"""
        result = review("diff", patch.replace("\n", "\r\n"))
        self.assertEqual([f["line"] for f in result["findings"]], [41])
        self.assertEqual(len(result["findings"][0]["context"]), 2)

    def test_unknown_language_warns(self):
        d = review("diff", "+++ b/lib.go\n@@ -0,0 +1 @@\n+package main")
        self.assertTrue(d["notes"])
        self.assertEqual(d["findings"], [])

    def test_rejects_malformed_input(self):
        for patch in ("", "def demo(): pass", "+++ b/app.py\n@@ -1 +1 @@\n+print(1)",
                      "+++ b/a.py\n@@ -0,0 +1 @@\n+x\n@@ -0,0 +1 @@\n+y",
                      "+++ b/foo.py\n@@ -1 +0,0 @@\n-a", "x" * 240001):
            with self.subTest(size=len(patch)), self.assertRaises(ReviewError):
                parse(patch)

    def test_caps_report(self):
        d = review("diff", "+++ b/main.py\n@@ -0,0 +1,102 @@\n" + "+print(1)\n" * 102)
        self.assertEqual(len(d["findings"]), 100)
        self.assertIn("102", d["notes"][0])

    def test_no_live_execution(self):
        self.assertEqual(findings('raise RuntimeError("should never execute")'), [])
