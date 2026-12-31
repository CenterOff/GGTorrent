from unittest import TestCase
from unittest.mock import patch
from pathlib import Path
import tempfile, subprocess, sys, os, json
import updater
from persistence import recovery
from services import subscriptions
from core import Engine, parse, lt, inspect_files, valid_tracker


def add(e):
    p = parse("magnet:?xt=urn:btih:" + "1" * 40)
    p.save_path = str(e.folder)
    return e.add(p, category="Игры", paused=True)


class Resilience(TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)

    def test_failed_network_init_releases_profile(self):
        with patch("bench.local_settings", side_effect=RuntimeError("Unavailable")):
            with self.assertRaisesRegex(RuntimeError, "Unavailable") as failure:
                Engine(self.root, True)
            self.assertIsNotNone(failure.exception)
        engine = Engine(self.root, True)
        engine.shutdown()

    def test_abort_before_first_alert(self):
        code = "from test_resilience import *;e=Engine(Path(sys.argv[1]),True);add(e);os._exit(23)"
        r = subprocess.run([sys.executable, "-X", "utf8", "-c", code, str(self.root)], timeout=20)
        self.assertEqual(r.returncode, 23)
        e = Engine(self.root, True)
        try:
            (k,) = e.handles
            self.assertTrue(e.jobs[k]["paused"] and e.jobs[k]["review"])
            self.assertEqual(e.jobs[k]["category"], "Игры")
        finally:
            e.shutdown()

    def test_broken_task_and_remove(self):
        e = Engine(self.root, True)
        k = add(e)
        e.shutdown()
        f = self.root / (k + ".resume")
        f.write_bytes(b"broken")
        e = Engine(self.root, True)
        try:
            self.assertIn(k, e.handles)
            self.assertTrue(e.jobs[k]["stopped"])
            e.remove(k)
        finally:
            e.shutdown()
        e = Engine(self.root, True)
        try:
            self.assertFalse(e.handles or e.jobs)
            self.assertFalse(list(self.root.glob("*.resume*")))
        finally:
            e.shutdown()

    def test_settings_recovery_requires_consent(self):
        e = Engine(self.root, True)
        k = add(e)
        e.c["updates"] = {"repo": "example/app", "mode": 2}
        e.c["feeds"] = [
            dict(
                mode=2,
                id="test",
                minutes=30,
                include="",
                exclude="",
                category="",
                url="https://example.org",
            )
        ]
        e.persist()
        e.c["downloads"] = 7
        e.shutdown()
        db = self.root / "settings.json"
        db.write_bytes(b"broken")
        self.assertRaises(RuntimeError, Engine, self.root, True, lambda: False)
        self.assertEqual(db.read_bytes(), b"broken")
        e = Engine(self.root, True, lambda: True)
        try:
            self.assertTrue(e.jobs[k]["stopped"])
            self.assertEqual(e.c["updates"]["mode"], 0)
            self.assertEqual(e.c["feeds"][0]["mode"], 0)
            self.assertEqual(next(self.root.glob("settings.damaged-*")).read_bytes(), b"broken")
        finally:
            e.shutdown()

    def test_write_failure(self):
        e = Engine(self.root, True)
        try:
            e.persist()
            before = e.db.read_bytes()
            with patch("persistence.recovery.atomic", side_effect=OSError("full")):
                self.assertRaises(OSError, add, e)
                self.assertRaises(OSError, e.configure, {"downloads": 9})
            self.assertEqual(e.db.read_bytes(), before)
            self.assertFalse(e.handles or e.jobs)
        finally:
            e.shutdown()

    def test_disconnected_destination(self):
        d = self.root / "dest"
        d.mkdir()
        e = Engine(self.root, True)
        p = parse("magnet:?xt=urn:btih:" + "2" * 40)
        p.save_path = str(d)
        k = e.add(p)
        e.shutdown()
        d.rmdir()
        e = Engine(self.root, True)
        self.assertNotIn(k, e.handles)
        self.assertTrue(e.jobs[k]["stopped"])
        e.update()
        d.mkdir()
        try:
            self.assertEqual(e.restore_tasks(), 1)
            self.assertEqual(e.restore_tasks(), 0)
            self.assertIn(k, e.handles)
            self.assertTrue(e.jobs[k]["stopped"])
        finally:
            e.shutdown()

    def test_system_runtime_is_not_packaged(self):
        from runtime_files import system_library

        for dll in (
            "VCRUNTIME140_1.dll",
            "MSVCP140.dll",
            "api-ms-win-core-timezone-l1-1-0.dll",
            "ucrtbase.dll",
        ):
            self.assertTrue(system_library(dll))
        for dll in ("Qt6Core.dll", "lab.dll", "libssl-3-x64.dll", "python312.dll"):
            self.assertFalse(system_library(dll))

    def test_channels(self):
        releases = [
            dict(tag_name="v1.0.0"),
            dict(tag_name="v1.1.0-beta", prerelease=True),
            dict(tag_name="v1.2.0-alpha"),
            dict(tag_name="v2.0.0", draft=True),
            dict(tag_name="v3.0.0", prerelease=True),
            dict(tag_name="nightly"),
        ]
        with patch.object(updater, "VERSION", "0.3.3-alpha"):
            self.assertEqual(
                [updater.latest_release(releases, c) for c in updater.CHANNELS],
                ["1.0.0", "1.1.0-beta", "1.2.0-alpha"],
            )
            self.assertLess(updater.version("1.0.0-alpha"), updater.version("1.0.0-beta"))
            self.assertLess(updater.version("1.0.0-beta"), updater.version("1.0.0"))
            with patch.object(
                updater, "https", return_value=b'[{"tag_name":"v9.0.0-alpha"}]'
            ) as request:
                self.assertIsNone(updater.download("owner/repo", "", self.root))
                request.assert_called_once()

    def test_hardlink(self):
        path = self.root / "original"
        path.write_bytes(b"ok")
        os.link(path, self.root / "file.bin")
        fs = lt.file_storage()
        fs.add_file("file.bin", 2)
        info = type("Info", (), {"layout": lambda self: fs})()
        self.assertRaises(ValueError, inspect_files, info, self.root)

    def test_incorrect_task_file(self):
        e = Engine(self.root, True)
        a = add(e)
        p = parse("magnet:?xt=urn:btih:" + "2" * 40)
        p.save_path = str(self.root)
        b = e.add(p)
        e.shutdown()
        (self.root / (a + ".resume")).write_bytes((self.root / (b + ".resume")).read_bytes())
        e = Engine(self.root, True)
        try:
            self.assertTrue(e.jobs[a]["stopped"])
            self.assertEqual(str(e.handles[a].info_hashes().v1), "1" * 40)
        finally:
            e.shutdown()

    def test_feed_and_addresses(self):
        from ipaddress import ip_address

        for ip in ("::1", "::ffff:127.0.0.1", "224.0.0.1", "127.0.0.1", "fe80::1", "169.254.0.1"):
            self.assertFalse(subscriptions.public_address(ip_address(ip)))
        self.assertTrue(subscriptions.public_address(ip_address("1.1.1.1")))
        self.assertFalse(valid_tracker("udp://224.0.0.1:6789"))
        self.assertRaises(
            ValueError,
            subscriptions.parse_feed,
            b"<rss>" + b"<x/>" * 60001 + b"</rss>",
            "https://example.org",
        )

    def test_missing_task_is_not_discarded(self):
        e = Engine(self.root, True)
        k = add(e)
        e.shutdown()
        f = self.root / (k + ".resume")
        f.rename(self.root / "detached")
        f.with_suffix(".resume.bak").unlink()
        e = Engine(self.root, True)
        self.assertNotIn(k, e.handles)
        self.assertIn(k, e.jobs)
        self.assertTrue(e.messages)
        e.shutdown()
        (self.root / "detached").rename(f)
        e = Engine(self.root, True)
        try:
            self.assertIn(k, e.handles)
            self.assertTrue(e.jobs[k]["stopped"])
        finally:
            e.shutdown()

    def test_no_downgrade_and_changed_package(self):
        if not Path("release/update.json").exists():
            self.skipTest("Build signed release assets first")
        raw = Path("release/update.json").read_bytes()
        meta = updater.verify_manifest(raw, updater.VERSION)
        path = self.root / meta["filename"]
        path.write_bytes(b"changed")
        item = path, updater.VERSION, raw
        with (
            patch.object(updater, "installed", return_value=True),
            patch.object(updater.subprocess, "Popen") as run,
        ):
            self.assertRaises(ValueError, updater.install, item)
            with patch.object(updater, "VERSION", "0.1.0"):
                self.assertRaises(ValueError, updater.install, item)
            run.assert_not_called()

    def test_channel_persists_and_cancels_staged_update(self):
        from client import Client, QApplication
        from automation import Control

        app = QApplication.instance() or QApplication([])
        w = Client(Engine(self.root, True))
        try:
            d = Control(w.services, True)
            self.assertEqual(
                d.channel.currentIndex(),
                updater.CHANNELS.index(w.services.e.c["updates"]["channel"]),
            )
            d.repo.setText("example/client")
            d.channel.setCurrentIndex(2)
            d.save_updates()
            w.services.ready = ("example", "0.5.0-alpha", b"")
            w.services.on_exit = True
            d.channel.setCurrentIndex(1)
            d.save_updates()
            self.assertFalse(w.services.ready or w.services.on_exit)
        finally:
            w.quit()
        e = Engine(self.root, True)
        try:
            self.assertEqual(e.c["updates"]["channel"], "beta")
        finally:
            e.shutdown()
