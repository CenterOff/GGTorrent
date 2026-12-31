from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace
import time, ssl, tempfile, http.client, uuid
from pathlib import Path
from urllib.parse import urlencode
from PySide6.QtWidgets import QApplication
import shellopen, remote
from networking.adaptive import Governor, Rotation
from options import DEFAULT, speed
from core import Engine


class ProductTests(TestCase):
    def test_share(self):
        c = DEFAULT | dict(share=True, line_down=100, line_up=20, pct_down=80)
        g = Governor()
        rates = speed(c, 1)[1]
        with patch(
            "networking.adaptive.counters",
            side_effect=[{"NIC": (0, 0)}, {"NIC": (10_000_000, 900_000)}],
        ):
            self.assertEqual(
                g.update(c, rates, True, (0, 0), 10)["download_rate_limit"], 10_000_000
            )
            r = g.update(c, rates, True, (2_000_000, 900_000), 11)
            self.assertEqual(r["download_rate_limit"], 3_250_000)
            self.assertEqual(r["upload_rate_limit"], 2_250_000)
        self.assertEqual(g.update(c, rates, False, (0, 0), 12), rates)

    def test_game(self):
        g = Governor()
        for ms in (20, 20, 20, 60, 65):
            g.paths.observe((ms, ms + 30, 2), 25)
        self.assertAlmostEqual(g.paths.scale, 0.75)
        for _ in range(3):
            g.paths.observe((22, 52, 2), 25)
        self.assertGreater(g.paths.scale, 0.75)
        for _ in range(3):
            g.paths.observe((None, None, None), 25)
        self.assertEqual(g.paths.misses, 3)

    def test_rotate(self):
        r = Rotation()
        jobs = {n: dict(paused=False, force=False) for n in "ab"}
        stats = {
            n: SimpleNamespace(
                is_finished=False, state=3, num_seeds=0, download_payload_rate=0, paused=n == "b"
            )
            for n in jobs
        }
        self.assertEqual(r.order(jobs, stats, 20, 1), ["a", "b"])
        self.assertEqual(r.order(jobs, stats, 20, 22), ["b", "a"])
        stats["b"].download_payload_rate = 100
        self.assertEqual(r.order(jobs, stats, 20, 44), ["b", "a"])
        self.assertEqual(r.order(jobs, stats, 0, 45), ["a", "b"])

    def test_shell(self):
        app = QApplication.instance() or QApplication([])
        received = []
        name = "ggtest-" + uuid.uuid4().hex
        srv = shellopen.listen(app, received.append, name)
        try:
            urls = [r"C:\тест\фильм.torrent", "magnet:?xt=urn:btih:" + "1" * 40]
            import subprocess, sys, json

            proc = subprocess.Popen(
                [
                    sys.executable,
                    "-c",
                    "import sys,json,shellopen;from PySide6.QtCore import QCoreApplication;app=QCoreApplication([]);assert shellopen.forward(json.loads(sys.argv[1]),sys.argv[2])",
                    json.dumps(urls),
                    name,
                ]
            )
            for _ in range(400):
                app.processEvents()
                if proc.poll() is not None and received:
                    break
                time.sleep(0.01)
            self.assertEqual(proc.wait(timeout=3), 0)
            self.assertEqual(received, [urls])
            for bad in ["https://example.com", "--self-test", r"\\server\x.torrent", "file.exe"]:
                self.assertRaises(ValueError, shellopen.forward, [bad], name)
        finally:
            srv.close()

    def test_registration(self):
        import windows_app

        values = list(windows_app.entries("C:/Program Files/GGTorrent.exe"))
        commands = [v for path, name, v in values if path.endswith("command")]
        self.assertEqual(commands, ['"C:/Program Files/GGTorrent.exe" "%1"'] * 2)
        self.assertFalse(any("UserChoice" in p for p, n, v in values))

    def test_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            e = Engine(path, True)
            e.persist()
            before = e.db.read_bytes()
            e.configure({"downloads": 7})
            self.assertEqual(e.db.with_suffix(".bak").read_bytes(), before)
            e.shutdown()
            e.db.write_text("broken")
            self.assertRaises(RuntimeError, Engine, path, True)

    def test_phone(self):
        import hashlib

        r = remote.Remote("127.0.0.1")
        r.rows = {"a": "<sample>"}

        def post(token, action="", origin=None):
            client = http.client.HTTPSConnection(
                r.addr, context=ssl._create_unverified_context(), timeout=3
            )
            client.connect()
            self.assertEqual(
                hashlib.sha256(client.sock.getpeercert(binary_form=True)).hexdigest(),
                r.fingerprint.replace(":", ""),
            )
            client.request(
                "POST",
                "/",
                urlencode(dict(token=token, action=action)),
                {"Origin": origin or "https://" + r.addr},
            )
            res = client.getresponse()
            data = res.read()
            client.close()
            return res.status, data

        try:
            self.assertEqual(post("no")[0], 403)
            self.assertEqual(post(r.token, "pause/a", "https://example.org")[0], 403)
            self.assertEqual(post(r.token, "remove/a")[0], 400)
            self.assertTrue(r.commands.empty())
            self.assertIn(b"&lt;sample&gt;", post(r.token, "pause/a")[1])
            self.assertEqual(r.commands.get_nowait(), ("a", "pause"))
            r.expires = 0
            self.assertEqual(post(r.token, "resume/a")[0], 403)
        finally:
            r.stop()
