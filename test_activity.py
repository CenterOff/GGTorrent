import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
import skin
from activity import Graph, Journal, Traffic, fmt


class ActivityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        skin.install(cls.app)

    def test_journal_filters_and_repeats(self):
        journal = Journal()
        journal.setMaximumBlockCount(3)
        journal.appendPlainText("10:45:02 Начало")
        for _ in range(2):
            journal.appendPlainText("10:45:03 Завершено — архив")
        journal.appendPlainText("10:45:04 Нет места", failed=True)
        self.assertEqual(journal.raw.blockCount(), 3)
        journal.filters.group.button(1).click()
        journal.query.setText("АРХИВ")
        self.assertEqual(journal.count, 2)
        journal.reveal(journal.table.topLevelItem(0), 0)
        self.assertEqual(journal.raw.textCursor().blockNumber(), 0)
        self.assertEqual(journal.raw.textCursor().selectedText(), "10:45:03 Завершено — архив")
        journal.toggle.click()
        journal.filters.group.button(2).click()
        self.assertEqual(journal.count, 0)
        journal.query.clear()
        self.assertEqual(journal.count, 1)

    def test_graph_history_and_keyboard(self):
        graph = Graph()
        try:
            graph.resize(580, 170)
            graph.show()
            graph.range.group.button(1).click()
            for value in range(80):
                graph.sample(value, 0)
            graph.set_minutes(1)
            self.app.processEvents()
            self.assertEqual(graph.range.group.checkedId(), 2)
            self.assertEqual(len(graph.times), 60)
            self.assertEqual(graph.points[0], (20, 0))
            QTest.keyClick(graph.plot, Qt.Key_Home)
            self.assertEqual(graph.plot.cursor_time, graph.times[0])
            QTest.keyClick(graph.plot, Qt.Key_End)
            self.assertIsNone(graph.plot.cursor_time)
            graph.set_minutes(60)
            self.assertEqual(graph.times.maxlen, 3600)
            self.assertEqual(graph.points[-1], (79, 0))
        finally:
            graph.close()

    def test_empty_traffic(self):
        chart = Traffic()
        chart.resize(520, 88)
        self.assertEqual(chart.height(), 88)
        self.assertFalse(chart.grab().isNull())
        self.assertEqual(fmt(0), "0 Б")
        self.assertEqual(fmt(1024**3), "1,0 ГиБ")

    def test_metrics_when_resized(self):
        from activity import Metrics

        metrics = Metrics()
        metrics.refresh([(f"Поле {i}", str(i)) for i in range(14)])
        try:
            metrics.show()
            for width, columns in [(1140, 2), (510, 1), (1140, 2)]:
                metrics.resize(width, 190)
                QTest.qWait(40)
                self.assertEqual(metrics.columns, columns)
                last = metrics.fields[-1][1]
                self.assertLess(last.geometry().bottom(), metrics.widget().height())
                if columns == 1:
                    self.assertGreater(metrics.verticalScrollBar().maximum(), 0)
        finally:
            metrics.close()
