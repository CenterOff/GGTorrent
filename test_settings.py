from unittest import TestCase
from unittest.mock import patch
from client import QApplication, Client, Engine, Preferences, Path, lt, MiB
from options import *
import tempfile, time


class SettingsTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_open_one_section(self):
        saved = []
        c = DEFAULT | dict(port=46123, verify_route=False)
        d = Preferences(None, c, saved.append, initial="Общие")
        self.assertEqual(sum(f is not None for f in d.forms), 1)
        self.assertNotIn("bind", d.fields)
        self.assertTrue(d.commit())
        self.assertEqual(saved[0], {k: c[k] for k in FIELDS})
        d.search.setText("а")
        self.assertEqual(sum(f is not None for f in d.forms), 1)
        d.search.setText("очередь записи")
        self.assertEqual(PAGES[d.nav.currentRow()][0], "Диск")
        d.write("hash_threads", 2)
        d.search.clear()
        d.nav.setCurrentRow(d.connection_index)
        self.assertEqual(d.fields["port"].value(), 46123)
        d.search.setText("Замер")
        self.assertEqual(d.nav.currentRow(), d.speed_index)
        d.search.clear()
        for index in reversed(range(len(PAGES))):
            d.nav.setCurrentRow(index)
            self.assertEqual(index, d.stack.currentIndex())
        self.assertEqual(d.values()["hash_threads"], 2)
        self.assertEqual(set(d.fields), set(FIELDS))
        d.reject()
        d.deleteLater()

    def test_schedule(self):
        c = DEFAULT | dict(schedule=True, week=3, start=22, end=5)
        for i in range(7):
            c[f"day{i}"] = i == 4
        self.assertTrue(speed(c, 23, 4)[0])
        self.assertTrue(speed(c, 4, 5)[0])
        self.assertFalse(speed(c, 5, 5)[0])
        self.assertFalse(speed(c, 23, 5)[0])
        self.assertTrue(speed(c | dict(alt=True), 13, 5)[0])
        self.assertFalse(speed(c | dict(week=2), 2, 5)[0])
        self.assertTrue(speed(c | dict(week=1), 2, 5)[0])

    def test_preferences(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            e = Engine(path, True)
            w = Client(e)
            w.show()
            try:
                d = Preferences(w, e.c, w.apply_settings)
                d.show()
                self.app.processEvents()
                self.assertEqual(d.values(), {k: DEFAULT[k] for k in FIELDS})
                d.search.setText("очередь записи")
                self.assertEqual(PAGES[d.nav.currentRow()][0], "Диск")
                d.search.clear()
                d.write("hash_threads", 2)
                d.reset()
                self.assertEqual(d.values()["hash_threads"], DEFAULT["hash_threads"])
                for k, (_, name, v, *bounds) in FIELDS.items():
                    if k == "dest":
                        v = tmp
                    elif k == "bind":
                        continue
                    elif isinstance(v, bool):
                        v = not v
                    elif len(bounds) == 1:
                        v = 1
                    elif isinstance(v, str):
                        v = "Пример"
                    else:
                        v = v + 1 if v < bounds[1] else v - 1
                    d.write(k, v)
                    self.assertEqual(d.values()[k], v, name)
                d.write("port", 0)
                d.write("direct", False)
                d.write("gaming", False)
                d.write("share", False)
                d.write("pct_down", 0)
                d.write("pct_up", 0)
                d.write("confirm_exit", False)
                d.write("tray", False)
                d.write("schedule", False)
                d.write("per_job", 25)
                d.write("per_upload", 9)
                d.write("week", 3)
                d.write("history", 9)
                d.write("log_lines", 750)
                changes = d.values()
                self.assertTrue(d.commit())
                self.assertTrue(w.sidebar.isHidden() and w.tabs.isHidden() and w.bar.isHidden())
                self.assertEqual(w.graph.points.maxlen, 540)
                self.assertEqual(w.log.maximumBlockCount(), 750)
                self.assertEqual(e.ctrl.window, changes["write_mb"] * MiB)
                self.assertFalse(w.table.alternatingRowColors())
                w.columns.actions()[0].trigger()
                self.assertTrue(w.table.isColumnHidden(1))
                p = lt.parse_magnet_uri("magnet:?xt=urn:btih:" + "1" * 40)
                p.save_path = tmp
                key = e.add(p, paused=True)
                h = e.handles[key]
                self.assertEqual(h.max_connections(), 25)
                self.assertEqual(h.max_uploads(), 9)
                self.assertTrue(h.flags() & lt.torrent_flags.disable_pex)
                self.assertTrue(h.flags() & lt.torrent_flags.sequential_download)
                self.assertEqual(e.session.get_settings()["download_rate_limit"], 1024)
                d.reject()
            finally:
                w.quit()
            e = Engine(path, True)
            try:
                for k, v in changes.items():
                    self.assertEqual(e.c[k], v, k)
                self.assertEqual(e.c["hidden_columns"], [1])
                self.assertTrue(e.jobs[key]["paused"])
                self.assertEqual(e.handles[key].max_connections(), 25)
                self.assertEqual(e.ctrl.window, changes["write_mb"] * MiB)
                self.assertRaises(ValueError, e.configure, {"schedule": True, "start": 9, "end": 9})
                self.assertFalse(e.c["schedule"])
                for port in (50445, 0):
                    e.configure({"port": port})
                    deadline = time.monotonic() + 8
                    while time.monotonic() < deadline:
                        e.update()
                        if e.online and not e.reconnecting and not e.session.is_paused():
                            break
                        time.sleep(0.025)
                    self.assertTrue(e.online, (port, e.session.is_listening(), e.messages))
                    self.assertFalse(e.reconnecting or e.session.is_paused())
                    self.assertTrue(e.jobs[key]["paused"])
            finally:
                e.shutdown()

    def test_libtorrent(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(DEFAULT, dict(dht=False)):
                e = Engine(Path(tmp))
            try:
                changes = {
                    k: not DEFAULT[k] if isinstance(DEFAULT[k], bool) else DEFAULT[k] + 1
                    for k in DIRECT
                }
                changes.update(
                    transport=2, incoming=False, hash_threads=2, connections=300, dht=False
                )
                e.configure(changes)
                actual = e.session.get_settings()
                for k, v in runtime(e.c).items():
                    self.assertEqual(actual[k], v, k)
                self.assertFalse(actual["enable_outgoing_tcp"])
                self.assertTrue(actual["enable_outgoing_utp"])
                self.assertFalse(actual["enable_incoming_utp"])
                e.configure({"transport": 1, "incoming": True})
                actual = e.session.get_settings()
                self.assertTrue(actual["enable_incoming_tcp"])
                self.assertFalse(actual["enable_incoming_utp"])
            finally:
                e.shutdown()
