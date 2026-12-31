from unittest import TestCase
from unittest.mock import patch
from client import QApplication, Client, Engine
from pathlib import Path
import tempfile, time, json
from services import subscriptions as rss
import automation, updater
from cryptography.exceptions import InvalidSignature

url = "https://example.org/rss"
magnet = "magnet:?xt=urn:btih:" + "a" * 40
feed = (
    "<rss><channel><item><title>Linux 24 iso</title><link>"
    + magnet
    + '</link></item><item><title>Linux beta</title><enclosure url="/new.torrent"/></item></channel></rss>'
).encode()


class Automation(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_atom(self):
        data = b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>x</title><link rel="enclosure" href="https://example.org/file"/></entry></feed>'
        self.assertEqual(rss.parse_feed(data, url)[0][2], "https://example.org/file")
        for bad in [b"<!DOCTYPE test><rss/>", b"\x00rss"]:
            self.assertRaises(ValueError, rss.parse_feed, bad, url)

    def test_limits(self):
        for bad in [
            "http://example.org",
            "https://127.0.0.1/",
            "https://[::1]/",
            "https://user@example.com",
            "https://example.org:8080",
        ]:
            self.assertRaises((ValueError, OSError), rss.https, bad, 123)
        self.assertRaises(ValueError, rss.https, "https://example.com", 50, github=True)

    def test_rules(self):
        self.assertTrue(rss.matches("Linux 24", dict(include="linux,24")))
        self.assertFalse(rss.matches("Linux beta", dict(include="linux", exclude="BETA")))
        with tempfile.TemporaryDirectory() as tmp:
            w = Client(Engine(Path(tmp), True))
            try:
                w.e.configure({"dest": tmp})
                d = automation.Control(w.services, False)
                d.url.setText(url)
                d.include.setText("linux")
                d.exclude.setText("beta")
                d.mode.setCurrentIndex(1)
                rule = d.save_rule()
                for _ in range(2):
                    with patch("services.subscriptions.https", return_value=feed):
                        w.services.scan(rule)
                        end = time.monotonic() + 3
                        while w.services.pending and time.monotonic() < end:
                            time.sleep(0.01)
                            w.tick()
                self.assertEqual(len(w.e.handles), 1)
                self.assertEqual(len(w.e.c["rss_seen"]), 1)
                self.assertTrue(next(iter(w.e.jobs.values()))["paused"])
                d.reject()
            finally:
                w.quit()
            self.assertEqual(
                json.loads((Path(tmp) / "settings.json").read_text("utf8"))["feeds"][0], rule
            )

    def test_official_repository_is_opt_in(self):
        from types import SimpleNamespace

        with patch.object(updater, "REPOSITORY", "owner/project"):
            engine = SimpleNamespace(c={})
            automation.Services(SimpleNamespace(e=engine))
            self.assertEqual(
                engine.c["updates"],
                dict(
                    repo="owner/project",
                    mode=0,
                    channel=updater.VERSION.partition("-")[2] or "stable",
                ),
            )
            engine.c["updates"].update(repo="custom/mirror", channel="beta")
            automation.Services(SimpleNamespace(e=engine))
            self.assertEqual(engine.c["updates"]["repo"], "custom/mirror")
            self.assertEqual(engine.c["updates"]["channel"], "beta")

    def test_release(self):
        folder = Path("release")
        if not (folder / "update.json").exists():
            self.skipTest("Build signed release assets first")
        raw = (folder / "update.json").read_bytes()
        meta = updater.verify_manifest(raw, updater.VERSION)
        body = (folder / meta["filename"]).read_bytes()
        updater.verify_file(meta, body)
        self.assertRaises(ValueError, updater.verify_file, meta, body[:-2])
        bad = json.loads(raw)
        bad["payload"] = "AAAA"
        self.assertRaises(
            InvalidSignature, updater.verify_manifest, json.dumps(bad), updater.VERSION
        )
        expected = updater.VERSION
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(updater, "VERSION", "0.2.0-alpha"),
            patch.object(
                updater,
                "https",
                side_effect=[json.dumps([{"tag_name": "v" + expected}]).encode(), raw, body],
            ),
        ):
            path, v, manifest = updater.download("owner/repo", "", Path(tmp), "alpha")
            self.assertEqual(v, expected)
            self.assertEqual(path.read_bytes(), body)
            self.assertEqual(raw, manifest)

    def test_no_downgrade(self):
        with patch.object(updater, "https", return_value=b'[{"tag_name":"v0.1.0-alpha"}]'):
            self.assertIsNone(updater.download("owner/repo", "", Path(".")))
        self.assertRaises(ValueError, updater.validate_repo, "https://example.org/foo")
