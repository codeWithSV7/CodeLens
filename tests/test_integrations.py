import json
import unittest
from unittest.mock import patch

import httpx

from codelens.diff import ReviewError
from codelens.review import review

URL = "https://github.com/example/shop/pull/123"
PR = {"title": "Test", "head": {"ref": "a", "sha": "abc"},
      "base": {"ref": "b", "sha": "def"}, "changed_files": 1}
FILES = [{"filename": "a.py", "patch": "@@ -0,0 +1 @@\n+print(1)", "additions": 1}]
PATCH = "+++ b/x.py\n@@ -2 +2,3 @@\n a = 1\n+print(a)\n+b = a + 1"
SUGGESTION = dict(path="x.py", line=4, severity="low", category="Maintenance", title="Name the offset",
                  why="Explain what 1 represents", fix="Give it a name", test="assert b == 2")


def response(obj, status=200):
    return httpx.Response(status, json=obj, request=httpx.Request("GET", URL))


@patch("codelens.integrations.httpx.Client")
class IntegrationTests(unittest.TestCase):
    def test_readonly_github(self, factory):
        client = factory.return_value.__enter__.return_value
        client.get.side_effect = [response(PR), response(FILES), response(PR)]
        result = review("github", URL)
        self.assertEqual(result["sha"], "abc")
        self.assertEqual(result["findings"][0]["path"], "a.py")
        self.assertTrue(all(c.args[0].startswith("https://api.github.com/repos/example/shop/") for c in client.get.call_args_list))
        client.post.assert_not_called()

    def test_changed_head(self, factory):
        client = factory.return_value.__enter__.return_value
        client.get.side_effect = [response(PR), response(FILES), response(dict(PR, head={"sha": "xyz"}))]
        with self.assertRaisesRegex(ReviewError, "PR changed"):
            review("github", URL)

    def test_truncated_patch(self, factory):
        client = factory.return_value.__enter__.return_value
        client.get.side_effect = [response(PR), response([dict(FILES[0], additions=2)]), response(PR)]
        with self.assertRaisesRegex(ReviewError, "partial"):
            review("github", URL)

    def test_invalid_url(self, factory):
        with self.assertRaises(ReviewError):
            review("github", "https://example.org/foo/r/pull/5")
        factory.assert_not_called()

    def test_access_denied(self, factory):
        factory.return_value.__enter__.return_value.get.return_value = response({}, 403)
        with self.assertRaisesRegex(ReviewError, "access"):
            review("github", URL)

    def test_ai_filters_duplicates_and_wrong_locations(self, factory):
        items = [dict(SUGGESTION, line=n) for n in [2, 3, 4, 4, 8]]
        items.append(dict(SUGGESTION, path="other.py"))
        post = factory.return_value.__enter__.return_value.post
        post.return_value = response({"message": {"content": json.dumps({"findings": items})}})
        d = review("diff", PATCH, ai=True)
        self.assertEqual([f["rule"] for f in d["findings"]], ["DBG01", "LLM"])
        self.assertIn("Filtered 5", d["notes"][0])
        self.assertTrue(d["model"])
        self.assertEqual(post.call_args.args[0], "http://127.0.0.1:11434/api/chat")
        self.assertIn("format", post.call_args.kwargs["json"])

    def test_ai_wrong_schema(self, factory):
        factory.return_value.__enter__.return_value.post.return_value = response({"message":{"content": '{"findings":[{}]}'}})
        d = review("diff", PATCH, ai=True)
        self.assertIsNone(d["model"])
        self.assertIn("validation", d["notes"][0])
        self.assertEqual(len(d["findings"]), 1)

    def test_ai_offline(self, factory):
        factory.return_value.__enter__.return_value.post.side_effect = httpx.ConnectError("unavailable")
        d = review("diff", PATCH, ai=True)
        self.assertIsNone(d["model"])
        self.assertIn("unavailable", d["notes"][0])
        self.assertEqual(len(d["findings"]), 1)
