from unittest import TestCase
from unittest.mock import patch
from client import QApplication, Client, Engine, Preferences, Path, lt
from options import speed, DEFAULT, validate
import tempfile, time


class LimitsTest(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_speeds(self):
        for pct in (20, 50, 80, 100):
            c = DEFAULT | dict(line_down=300, line_up=50, pct_down=pct, pct_up=pct)
            active, rates = speed(c, 1)
            self.assertFalse(active)
            self.assertEqual(rates["download_rate_limit"], 300 * 1250 * pct)
            self.assertEqual(rates["upload_rate_limit"], 50 * 1250 * pct)
            active, rates = speed(c | dict(schedule=True), 12)
            self.assertTrue(active)
            self.assertEqual(rates["download_rate_limit"], 2048 * 1024)
        self.assertRaises(ValueError, validate, DEFAULT | dict(pct_up=50))
        self.assertEqual(speed(DEFAULT, 15)[1]["download_rate_limit"], 0)

    def test_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            e = Engine(path, True)
            w = Client(e)
            try:
                e.configure(dict(downloads=1))
                for i in ("a", "b"):
                    p = lt.parse_magnet_uri("magnet:?xt=urn:btih:" + i * 40)
                    p.save_path = tmp
                    key = e.add(p)
                w.tick()
                self.assertEqual(w.status[key][1], "В очереди")
                w.table.setCurrentItem(w.rows[key])
                w.actions["force_start"].trigger()
                self.assertTrue(e.jobs[key]["force"])
                self.assertFalse(e.handles[key].status().paused)
                self.assertNotEqual(w.status[key][1], "В очереди")
                w.actions["go"].trigger()
                self.assertTrue(e.jobs[key]["force"])
                w.actions["halt"].trigger()
                self.assertTrue(e.handles[key].status().paused)
                w.actions["go"].trigger()
                self.assertEqual(w.status[key][1], "Остановлено")
                self.assertTrue(e.jobs[key]["stopped"])
            finally:
                w.quit()
            e = Engine(path, True)
            try:
                self.assertEqual(e.update()[key][1], "Остановлено")
                e.control(key, "resume")
                self.assertFalse(e.jobs[key]["force"])
                self.assertEqual(e.update()[key][1], "В очереди")
                e.configure({"direct": True})
                e.control(key, "force_start")
                self.assertEqual(e.update()[key][1], "Нет интерфейса")
                self.assertTrue(e.session.is_paused())
            finally:
                e.shutdown()

    def test_buttons(self):
        with tempfile.TemporaryDirectory() as tmp:
            e = Engine(Path(tmp), True)
            w = Client(e)
            try:
                d = Preferences(w, e.c, w.apply_settings)
                d.nav.setCurrentRow(d.speed_index)
                with patch("bandwidth.measure", return_value=(300, 50)):
                    d.limits.test.click()
                    end = time.monotonic() + 2
                    while d.limits.busy and time.monotonic() < end:
                        self.app.processEvents()
                        time.sleep(0.01)
                self.assertEqual(d.values()["line_down"], 300)
                d.limits.buttons["down", 50].click()
                d.limits.buttons["up", 20].click()
                w.apply_settings(d.values())
                self.assertEqual(e.session.get_settings()["download_rate_limit"], 18750000)
                self.assertEqual(e.session.get_settings()["upload_rate_limit"], 1250000)
                for unit in (0, 1):
                    d.limits.units.setCurrentIndex(unit)
                    for n in (50, 100, 300):
                        d.limits.fixed("up", n)
                        self.assertLessEqual(
                            abs(d.values()["up"] * 1024 - n * (1000000 if unit else 125000)), 512
                        )
                d.limits.buttons["down", 0].click()
                self.assertEqual(d.values()["down"], 0)
                d.reject()
            finally:
                w.quit()
            e = Engine(Path(tmp), True)
            try:
                self.assertEqual(e.session.get_settings()["download_rate_limit"], 18750000)
            finally:
                e.shutdown()
