"""GET /api/start needs a session."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from webtests import test_api  # noqa: E402


class Route(test_api.ApiCase):
    def test_needs_session(self):
        self.assertEqual(self.client.get("/api/start").status_code, 401)


class Gallery(unittest.TestCase):
    def test_the_coaches_page_lists_the_ten_with_samples(self):
        """What the Coaches page offers is the ten stock local coaches, each with a sample on the media bucket."""
        import tomllib
        from pathlib import Path
        from webapp import hosted
        from webapp.routes import account
        root = Path(__file__).resolve().parents[2]
        roster = tomllib.loads((root / "coaches" / "roster.toml").read_text(encoding="utf-8"))
        rows = [{"slug": f"coach-{c['slug']}-local", "name": c["name"], "kind": "local", "shipped": True}
                for c in roster["coach"]]
        rows += [{"slug": f"coach-{c['slug']}-openrouter", "name": c["name"], "kind": "web", "shipped": True,
                  "service": "openrouter", "model": "google/gemini-3.8-flash-lite-tts"} for c in roster["web_coach"]]
        listed = hosted.coaches(rows)
        self.assertEqual(sorted(c["slug"] for c in listed), sorted(r["slug"] for r in rows if r["kind"] == "local"))
        self.assertEqual(len(listed), 10)
        for c in listed:
            self.assertTrue(account.stock_sample_url(str(root), c["slug"]), c["slug"])


if __name__ == "__main__":
    unittest.main()
