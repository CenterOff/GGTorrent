import queue, unittest, tempfile, threading
from pathlib import Path
from unittest.mock import patch
from networking import latency, throughput, adaptive
from client import QApplication, Client, Engine, Preferences, lt
from options import DEFAULT, speed


class Quality(unittest.TestCase):
    def test_server_must_confirm_both_directions(self):
        def simulate(c, up, n, payload, server):
            if server != throughput.MOSCOW and up:
                raise TimeoutError()

        log = []
        with (
            patch.object(throughput, "transfer", side_effect=simulate),
            patch.object(throughput.http.client, "HTTPSConnection") as conn,
        ):
            winner = throughput.select_server("192.0.2.1", log.append, lambda: False)
            self.assertEqual(winner, throughput.MOSCOW)
            self.assertTrue(
                all(
                    call.kwargs["source_address"] == ("192.0.2.1", 0)
                    for call in conn.call_args_list
                )
            )
            self.assertEqual(log[-1], ("server", winner.name))
        with patch.object(throughput, "transfer", side_effect=TimeoutError()):
            with self.assertRaises(OSError):
                throughput.select_server("", log.append, lambda: False)

    def test_librespeed_payload(self):
        from unittest.mock import MagicMock

        c = MagicMock()
        response = c.getresponse.return_value.__enter__.return_value
        response.status = 200
        response.getheader.return_value = "application/octet-stream"
        response.read.side_effect = [b"a" * 65536] * 16 + [b""]
        seen = []
        throughput.transfer(c, False, throughput.MIB, None, throughput.MOSCOW, seen.append)
        self.assertEqual(sum(seen), throughput.MIB)
        self.assertTrue(c.request.call_args.args[1].startswith("/garbage?ckSize=1&"))
        response.getheader.return_value = "text/html"
        with self.assertRaises(OSError):
            throughput.transfer(c, False, throughput.MIB, None, throughput.MOSCOW)

    def test_ramp_and_spike(self):
        rates = [25, 56, 86, 115, 177, 283, 398, 529, 716, 424, 466, 492]
        rows = [(i / 2, (i + 1) / 2, 62500 * v) for i, v in enumerate(rates)]
        self.assertEqual(throughput.summarize(rows, 6, [], 4).mbps, 479)
        self.assertEqual(
            throughput.summarize(
                [(a, b, 62500 * (600 if a == 4 else 100)) for a, b, n in rows], 6, [], 4
            ).mbps,
            100,
        )

    def test_small_blocks_do_not_set_limits(self):
        app = QApplication.instance() or QApplication([])
        d = Preferences(None, DEFAULT, lambda *_: None, initial="Скорость")
        ui = d.limits
        ui.events = queue.SimpleQueue()
        ui.stop = threading.Event()
        ui.busy = True
        ui.events.put(("progress", ("limited", False)))
        ui.events.put(("progress", ("point", False, 1.3, 3)))
        ui.events.put(("result", (1.3, 1.4)))
        ui.poll()
        self.assertIsNone(ui.plot.final)
        self.assertFalse(ui.use.isEnabled())
        self.assertIsNone(ui.result)
        self.assertEqual(d.values()["line_down"], DEFAULT["line_down"])
        d.reject()

    def test_intervals(self):
        rows = [
            (i / 2, (i + 1) / 2, 7812500 if i > 1 else 1000) for i in range(12) for _ in range(4)
        ]
        sample = throughput.summarize(rows, 6, [(15, 20, None), (17, 22, None)], 4)
        self.assertEqual(sample.mbps, 500)
        self.assertTrue(sample.stable)
        self.assertEqual(sample.jitter, 2)
        self.assertEqual(sample.latency, (16, 21, None))
        rows[12] = (1.5, 2, 90000000)
        result = throughput.summarize(rows, 6, [], 4)
        self.assertFalse(result.stable)
        self.assertEqual(result.mbps, 500)
        self.assertRaises(OSError, throughput.summarize, [], 6, [], 0)

    def test_cancellation(self):
        with patch("networking.latency.probe") as probe:
            self.assertRaises(InterruptedError, throughput.measure, cancelled=lambda: True)
            probe.assert_not_called()

    def test_per_route(self):
        p = latency.Paths()
        for values in [(15, 70, 2)] * 3 + [(90, 72, 2), (100, 70, 2)]:
            p.observe(values, 25)
        self.assertEqual(p.scale, 1)
        for _ in range(2):
            p.observe((65, 123, 3), 25)
        self.assertEqual(p.scale, 0.75)
        for _ in range(2):
            p.observe((18, 72, 45), 25)
        self.assertLess(p.scale, 0.75)
        self.assertIsNotNone(p.spread[0])

    def test_shared_profile_migration(self):
        import json
        from persistence.recovery import read_config

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.json"
            old = dict(jobs={}, game_auto=True, game_cs=3, game_pubg=3, game_dota=3)
            path.write_text(json.dumps(old))
            c = read_config(path)
            self.assertTrue(c["game_auto"])
            self.assertEqual(c["game_profile"], 2)
            self.assertNotIn("game_cs", c)
            path.write_text(json.dumps(old | dict(game_cs=0)))
            self.assertFalse(read_config(path)["game_auto"])

    def test_manual_game_pause(self):
        from options import validate

        c = DEFAULT | dict(gaming=True, game_profile=2)
        validate(c)
        g = adaptive.Governor(isolated=True)
        rates = speed(c, 1)[1]
        g.update(c, rates, True, (0, 0), 1)
        self.assertTrue(g.hold)
        self.assertEqual(g.note, "Игровой режим")
        g.update(c | dict(gaming=False), rates, True, (0, 0), 2)
        self.assertFalse(g.hold)

    def test_auto_profile(self):
        c = DEFAULT | dict(game_auto=True, line_down=500, line_up=150, pct_down=20, game_profile=1)
        rates = speed(c, 1)[1]
        g = adaptive.Governor(isolated=True)

        def run(t):
            return g.update(c, rates, True, (0, 0), t)

        self.assertEqual(run(1), rates)
        g.pending.append({"cs2.exe"})
        self.assertLess(run(2)["download_rate_limit"], rates["download_rate_limit"])
        self.assertEqual(g.profile[1], 2)
        self.assertEqual(g.note, "Игровой режим")
        g.pending.append({"cs2.exe", "tslgame.exe"})
        run(3)
        self.assertFalse(g.hold)
        self.assertEqual(g.profile[1], 2)
        g.pending.append(set())
        self.assertEqual(run(4), rates)
        self.assertFalse(g.active or g.hold)
        self.assertEqual(g.scale, 1)

    def test_pause_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            e = Engine(Path(tmp), True)
            try:
                e.configure(dict(game_auto=True, game_profile=2))
                p = lt.parse_magnet_uri("magnet:?xt=urn:btih:" + "1" * 40)
                p.save_path = tmp
                k = e.add(p)
                e.gov.pending.append({"cs2.exe"})
                self.assertEqual(e.update()[k][1], "Пауза")
                self.assertFalse(e.jobs[k]["paused"])
                e.gov.pending.append(set())
                e.update()
                self.assertFalse(e.handles[k].status().paused)
                e.gov.pending.append({"cs2.exe"})
                e.update()
                e.control(k, "halt")
                e.gov.pending.append(set())
                self.assertEqual(e.update()[k][1], "Остановлено")
            finally:
                e.shutdown()

    def test_no_overwrite(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            w = Client(Engine(Path(tmp), True))
            try:
                d = Preferences(w, w.e.c, w.apply_settings)
                d.write("line_down", 500)
                d.write("line_up", 100)
                ui = d.limits
                ui.events = queue.SimpleQueue()
                ui.stop = threading.Event()
                ui.busy = True
                data = throughput.Reading(225, True, [224, 226], (24, 60, None), 2)
                ui.events.put(("progress", ("report", [(10, 30, None)], data, data)))
                ui.events.put(("result", (225, 225)))
                ui.poll()
                self.assertEqual(d.values()["line_down"], 500)
                self.assertEqual(d.values()["line_up"], 100)
                ui.use.click()
                self.assertEqual(d.values()["line_down"], 225)
                d.reject()
                self.assertEqual(w.e.c["line_down"], 0)
            finally:
                w.quit()

    def test_retry_handshake(self):
        from unittest.mock import MagicMock

        failed = [MagicMock() for _ in range(4)]
        for conn in failed:
            conn.connect.side_effect = TimeoutError("handshake timed out")
        ready = [MagicMock() for _ in range(4)]
        log = []
        with patch("networking.throughput.http.client.HTTPSConnection", side_effect=failed + ready):
            streams = throughput.connect_streams("", False, log.append, lambda: False)
        self.assertEqual(set(streams), set(ready))
        self.assertTrue(all(c.close.called for c in failed))
        self.assertEqual(log[-1][2:4], (2, 4))

    def test_partial_connection(self):
        from unittest.mock import MagicMock

        ready = MagicMock()
        log = []
        with patch(
            "networking.throughput.http.client.HTTPSConnection",
            side_effect=[TimeoutError(), ready, TimeoutError(), TimeoutError()],
        ):
            streams = throughput.connect_streams("", True, log.append, lambda: False)
        self.assertEqual(streams, [ready])
        self.assertEqual(log[-1][2:4], (1, 1))

    def test_certificate_failure(self):
        import ssl

        with patch(
            "networking.throughput.http.client.HTTPSConnection",
            side_effect=ssl.SSLCertVerificationError("untrusted"),
        ) as create:
            with self.assertRaisesRegex(OSError, "сертификат"):
                throughput.connect_streams("", False, lambda msg: None, lambda: False)
            self.assertEqual(create.call_count, 4)
