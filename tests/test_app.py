from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from codelens.app import app


class AppTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        db = patch("codelens.app.DB", Path(folder.name) / "test.sqlite3")
        db.start()
        self.addCleanup(db.stop)
        self.client = TestClient(app, base_url="http://127.0.0.1:8765", headers={"X-CodeLens": "local"})
        self.addCleanup(self.client.close)

    def test_web_assets(self):
        for path in ("/", "/assets/app.js", "/assets/app.css", "/assets/mark.svg", "/api/config"):
            self.assertEqual(self.client.get(path).status_code, 200)

    def test_review_lifecycle(self):
        payload = self.client.post("/api/reviews", json={"kind": "sample"}).json()
        url = "/api/reviews/" + payload["id"]
        self.assertEqual(self.client.get(url).json()["title"], payload["title"])
        for status in ("reviewed", "open", "dismissed"):
            self.assertEqual(self.client.patch(url + "/findings/0", json={"status": status}).status_code, 200)
            self.assertEqual(self.client.get("/api/reviews").json()[0]["findings"][0]["status"], status)
        report = self.client.get(url + "/report")
        self.assertIn("attachment", report.headers["content-disposition"])
        self.assertIn("dismissed", report.text)
        self.assertEqual(self.client.delete(url).status_code, 200)
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_cross_origin_rejected(self):
        response = self.client.post("/api/reviews", json={"kind":"sample"}, headers={"origin":"https://example.org"})
        self.assertEqual(response.status_code, 403)

    def test_bad_diff(self):
        response = self.client.post("/api/reviews", json={"kind":"diff", "value":"not a diff"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.client.get("/api/reviews").json(), [])

    def test_retention(self):
        first = None
        for _ in range(51):
            result = self.client.post("/api/reviews", json={"kind":"sample"}).json()
            first = first or result["id"]
        self.assertEqual(len(self.client.get("/api/reviews").json()), 50)
        self.assertEqual(self.client.get("/api/reviews/" + first).status_code, 404)
