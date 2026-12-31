import tempfile, unittest
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from client import QApplication, Client, Engine


class Interface(unittest.TestCase):
    def test_empty_filter_brand_and_tray(self):
        from unittest.mock import patch
        from client import QSystemTrayIcon
        import skin

        app = QApplication.instance() or QApplication([])
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(QSystemTrayIcon, "isSystemTrayAvailable", return_value=True),
        ):
            w = Client(Engine(Path(tmp), True))
            try:
                w.show()
                w.sidebar.setCurrentItem(w.sidebar.topLevelItem(1))
                w.tick()
                app.processEvents()
                self.assertTrue(w.ui.empty.isVisible())
                self.assertEqual(
                    w.ui.empty.logo.toImage(), skin.QPixmap(str(skin.ROOT / "drive.png")).toImage()
                )
                w.close()
                self.assertFalse(w.isVisible())
                self.assertTrue(w.timer.isActive())
                w.tray.activated.emit(QSystemTrayIcon.Context)
                self.assertFalse(w.isVisible())
                for key in (
                    "file",
                    "magnet",
                    "go",
                    "stop",
                    "halt_all",
                    "quiet",
                    "speed",
                    "settings",
                    "quit",
                ):
                    self.assertIn(w.actions[key], w.tray.contextMenu().actions())
                w.tray.activated.emit(QSystemTrayIcon.Trigger)
                self.assertTrue(w.isVisible())
                w.close()
                w.actions["quit"].trigger()
                self.assertFalse(w.timer.isActive())
            finally:
                if w.timer.isActive():
                    w.quit()

    def test_hints_and_keyboard(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            w = Client(Engine(Path(tmp), True))
            try:
                w.show()
                self.assertEqual(w.ui.inspector.u.subject.textFormat(), Qt.PlainText)
                for width in (850, 1660, 1050):
                    w.resize(width, 720)
                    app.processEvents()
                    self.assertFalse(any(w.tabs.tabToolTip(i) for i in range(w.tabs.count())))
                    self.assertTrue(all(not b.toolTip() for b in w.ui.shortcuts.values()))
                    self.assertFalse(w.sidebar.topLevelItem(0).toolTip(0))
                    self.assertIn("Ctrl+L", w.ui.tools["quiet"].toolTip())
                    if w.ui.tools["file"].toolButtonStyle() == Qt.ToolButtonTextBesideIcon:
                        self.assertFalse(w.ui.tools["file"].toolTip())
                w.search.setFocus()
                tabs = w.tabs.tabBar()
                tabs.setFocus(Qt.TabFocusReason)
                app.processEvents()
                self.assertTrue(tabs.property("keyFocus"))
                QTest.mouseClick(tabs, Qt.LeftButton, pos=tabs.tabRect(0).center())
                self.assertFalse(tabs.property("keyFocus"))
                b = w.ui.tools["open"]
                b.setEnabled(True)
                b.setFocus(Qt.TabFocusReason)
                app.processEvents()
                self.assertTrue(b.property("keyFocus"))
                QTest.mousePress(b, Qt.LeftButton)
                self.assertFalse(b.property("keyFocus"))
                b.setEnabled(False)
                QTest.mouseRelease(b, Qt.LeftButton)
            finally:
                w.quit()
