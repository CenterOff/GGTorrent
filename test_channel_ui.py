import unittest
from unittest.mock import patch
from PySide6.QtWidgets import QApplication
from lang import tr
from options import DEFAULT
from panels import Preferences
from networking.throughput import Reading
import skin


class ChannelPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        skin.install(cls.app)

    def setUp(self):
        with patch("panels.interfaces", return_value=[]):
            self.d = Preferences(None, DEFAULT, lambda *_: self.fail("Unexpected commit"))
        self.d.nav.setCurrentRow(self.d.speed_index)
        self.ui = self.d.limits

    def tearDown(self):
        self.d.reject()
        self.d.deleteLater()
        self.app.processEvents()

    def start(self):
        with patch("bandwidth.threading.Thread") as thread:
            self.ui.launch()
            thread.return_value.start.assert_called_once()
        self.assertTrue(self.ui.busy)

    def finish(self, stable=True):
        self.start()
        self.ui.events.put(
            (
                "progress",
                (
                    "report",
                    [(8, None, None)],
                    Reading(125, stable, [120, 130], (14, None, None), 1.5),
                    Reading(20, True, [18, 22], (11, 28, None), None),
                ),
            )
        )
        self.ui.events.put(("result", (125, 20)))
        self.ui.poll()

    def test_sustained_torrent_rate_prevents_auto_limits(self):
        from types import SimpleNamespace

        self.start()
        self.ui.e = SimpleNamespace(torrent_reference=410)
        self.ui.events.put(("progress", ("server", "HOSTKEY")))
        self.ui.events.put(("result", (80, 90)))
        self.ui.poll()
        self.assertIn("HOSTKEY", self.ui.note.text())
        self.assertFalse(self.ui.use.isEnabled())
        self.assertIsNone(self.ui.result)
        self.assertEqual(self.d.values()["line_down"], 0)

    def test_partial_and_unstable(self):
        self.finish(False)
        self.assertFalse(self.ui.stable)
        self.assertEqual(self.d.values()["line_down"], 0)
        self.assertTrue(self.ui.use.isEnabled())
        self.assertEqual(self.ui.details.cells[4].text(), "—")
        self.assertEqual(self.ui.details.cells[-1].text(), "—")
        self.assertIn("28", self.ui.details.cells[5].text())
        self.assertIn(tr("Нестабильно, повторите замер"), self.ui.note.text())

    def test_one_saved_direction_and_reset(self):
        self.d.write("line_up", 75)
        self.finish()
        self.assertEqual(self.d.values()["line_up"], 75)
        self.assertEqual(self.d.values()["line_down"], 0)
        self.ui.use.click()
        self.assertEqual(self.d.values()["line_down"], 125)
        self.d.reset()
        self.assertIsNone(self.ui.result)
        self.assertIsNone(self.ui.plot.final)
        self.assertFalse(self.ui.use.isEnabled())
        self.assertTrue(all(c.text() == "—" for c in self.ui.details.cells))

    def test_plan_is_explicit_and_local(self):
        self.d.write("line_down", 400)
        self.finish()
        self.assertNotIn("%", self.ui.relative.text())
        self.ui.tariff[0].setValue(250)
        self.assertEqual(self.ui.relative.text().count("%"), 1)
        self.assertIn("50", self.ui.relative.text())
        self.ui.tariff[0].setValue(0)
        self.assertNotIn("%", self.ui.relative.text())
        self.assertEqual(self.d.values()["line_down"], 400)

    def test_failure_after_good_result(self):
        self.finish()
        self.assertEqual(self.d.values()["line_up"], 20)
        self.start()
        self.ui.events.put(("error", "Timeout"))
        self.ui.poll()
        self.assertFalse(self.ui.busy)
        self.assertFalse(self.ui.test.testing)
        self.assertFalse(self.ui.use.isEnabled())
        self.assertIsNone(self.ui.plot.final)
        self.assertIn("Timeout", self.ui.note.text())
        self.assertEqual(self.d.values()["line_up"], 20)

    def test_cancel_drops_late_report(self):
        self.start()
        self.ui.cancel()
        self.assertTrue(self.ui.stop.is_set())
        self.ui.events.put(("result", (100, 25)))
        self.ui.poll()
        self.assertIsNone(self.ui.result)
        self.assertEqual(self.d.values()["line_down"], 0)
