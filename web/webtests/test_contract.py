"""What clients already installed rely on, pinned (0.111.0): `./harmonicfitness sync` and `pull` on listeners' computers
(tools/websync.py, tools/webpull.py) and the page (client/src/lib/api.ts). A key or status here changes only by adding:
a breaking change goes behind a new route or a capability, never into these."""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from webapp import media, refusals, store  # noqa: E402
from webtests.dbcase import committed  # noqa: E402
from webtests.test_api import ApiCase  # noqa: E402

API_TS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "client", "src", "lib", "api.ts")


class Codes(ApiCase):
    def test_every_code_the_server_names_is_one_the_page_knows(self):
        with open(API_TS, encoding="utf-8") as f:
            ts = f.read()
        union = re.search(r"export type ErrorCode =(.*?);", ts, re.S).group(1)
        page = set(re.findall(r'"([a-z_]+)"', union))
        named = {v for k, v in vars(refusals).items() if k.isupper() and isinstance(v, str) and re.fullmatch(r"[a-z_]+", v)}
        server = set(refusals.ERROR_CODES.values()) | named | {"error"}
        self.assertEqual(server - page, set())

    def test_every_refusal_carries_its_code_at_the_top_and_inside(self):
        r = self.client.get("/api/me")
        self.assertEqual(r.status_code, 401)
        body = r.json()
        self.assertEqual((body["code"], body["error"]["code"]), ("not_signed_in", "not_signed_in"))
        self.assertIsInstance(body["detail"], str)


class Sync(ApiCase):
    """The routes `./harmonicfitness sync` and `pull` call, their statuses and the keys they read."""

    def test_the_sync_routes_answer_as_installed_clients_read_them(self):
        _, uk = self.signed_in()
        committed(store.write_back, self.conn, uk, {"profile.md": b"+++\nschema = 6\n+++\n"}, {})
        listing = self.client.get("/api/sync")
        self.assertEqual(listing.status_code, 200)
        self.assertLessEqual({"fingerprint", "files"}, set(listing.json()))
        for f in listing.json()["files"]:
            self.assertLessEqual({"path", "version", "sha256"}, set(f))
        same = self.client.get("/api/sync", params={"since": listing.json()["fingerprint"]})
        self.assertEqual((same.status_code, same.json().get("unchanged")), (200, True))

        path = listing.json()["files"][0]["path"]
        read = self.client.post("/api/sync/read", json={"paths": [path]}, headers=self.origin())
        self.assertEqual(read.status_code, 200)
        self.assertLessEqual({"path", "version", "body"}, set(read.json()["files"][0]))

        write = self.client.post("/api/sync/write", json={"changes": [{"path": "log.md", "body": "eA=="}]},
                                 headers=self.origin())
        self.assertEqual(write.status_code, 200)
        self.assertLessEqual({"written", "conflicts", "refused", "fingerprint"}, set(write.json()))

        put = self.client.put("/api/sync/audio/abc123", params={"name": "Workout", "made_at": "2026-11-01T10:00:00+00:00"},
                              content=b"ID3" + bytes(64), headers={"Content-Type": "audio/mpeg", **self.origin()})
        self.assertEqual(put.status_code, 200)   # sync reads any 2xx since 0.111.0; older copies read exactly 200
        self.assertLessEqual({"id", "kept"}, set(put.json()))
        audio = self.client.get("/api/sync/audio")
        self.assertEqual(audio.status_code, 200)
        self.assertLessEqual({"keep", "audio"}, set(audio.json()))
        self.assertLessEqual({"build_id", "id", "name", "bytes", "made_at"}, set(audio.json()["audio"][0]))
        mid = audio.json()["audio"][0]["id"]
        self.assertEqual(self.client.get(f"/api/media/{mid}", params={"download": 1}).status_code, 200)
        self.assertEqual(committed(media.forget_builds, self.conn, uk, ["abc123"]), 1)
        self.assertEqual(self.client.get(f"/api/media/{mid}", params={"download": 1}).status_code, 404)

    def test_the_schema_builds_and_names_the_sync_shapes(self):
        """Not served (openapi_url=None), but built here, so a response model that can't be described fails CI."""
        schema = self.app.openapi()
        for name in ("SyncListing", "SyncFiles", "SyncWritten", "SyncAudio", "AudioKept"):
            self.assertIn(name, schema["components"]["schemas"])

    def test_pull_reads_these_statuses(self):
        self.signed_in()
        self.assertEqual(self.client.get("/api/conversations/latest").status_code, 204)   # none yet
        self.assertEqual(self.client.get("/api/conversations/999999/history").status_code, 404)
        self.assertEqual(self.client.get("/api/export").status_code, 200)
        self.assertEqual(self.client.get("/api/no-such-route").status_code, 404)   # how sync tells an older app

    def test_a_wrong_password_is_400(self):
        """webpull reads 400 as "wrong username or password" (401 would read as signed out)."""
        r = self.client.post("/api/sign-in", json={"username": "nobody", "password": "wrong one"},
                             headers=self.origin())
        self.assertEqual(r.status_code, 400)
