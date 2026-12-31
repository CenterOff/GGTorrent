from unittest import TestCase
from unittest.mock import patch
from pathlib import Path
import tempfile, time
from client import Client, QApplication
from core import Engine, lt, parse, MiB
from removal import preview, DeleteDialog


class Removal(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name).resolve()
        self.folder = self.root / "downloads"
        self.folder.mkdir()
        self.e = Engine(self.root, True)

    def tearDown(self):
        if not self.e.lock.closed:
            self.e.shutdown()

    def task(self, names=("game/data.bin",), priorities=None):
        fs = []
        for name in names:
            f = self.folder / name
            f.parent.mkdir(exist_ok=True, parents=True)
            f.write_bytes(b"G" * 32768)
            fs.append(lt.create_file_entry(name, 32768))
        t = lt.create_torrent(fs, 16384, lt.create_torrent.v1_only)
        lt.set_piece_hashes(t, str(self.folder))
        p = lt.load_torrent_buffer(lt.bencode(t.generate()))
        p.save_path = str(self.folder)
        if priorities:
            p.file_priorities = priorities
        k = self.e.add(p)
        end = time.monotonic() + 7
        while not self.e.update()[k][0].is_finished:
            if time.monotonic() > end:
                raise AssertionError("Local check failed")
            time.sleep(0.025)
        return k

    def test_selective(self):
        k = self.task(("game/data.bin", "game/other.bin"), [4, 0])
        extra = self.folder / "game" / "notes.txt"
        extra.write_text("leave me")
        plan = preview(self.e, [k])
        self.assertEqual(list(plan.files), [extra.parent / "data.bin"])
        self.assertEqual(self.e.remove_many([k], plan), [])
        self.assertFalse((extra.parent / "data.bin").exists())
        self.assertTrue(extra.exists() and (extra.parent / "other.bin").exists())
        self.assertTrue(self.folder.exists())
        self.assertFalse(self.e.jobs)

    def test_shared(self):
        a = self.task()
        b = self.task(("game/data.bin", "game/two.bin"))
        plan = preview(self.e, [a])
        self.assertFalse(plan.files)
        self.assertEqual(plan.skipped, 1)
        self.e.remove_many([a], plan)
        self.assertTrue((self.folder / "game/data.bin").exists())
        self.assertIn(b, self.e.jobs)

    def test_replaced(self):
        k = self.task()
        plan = preview(self.e, [k])
        p = next(iter(plan.files))
        p.rename(p.with_suffix(".original"))
        p.write_bytes(b"new")
        self.assertRaises(ValueError, self.e.remove_many, [k], plan)
        self.assertIn(k, self.e.jobs)
        self.assertEqual(p.read_bytes(), b"new")

    def test_no_disk_changes_on_write_error(self):
        k = self.task()
        plan = preview(self.e, [k])
        with patch("persistence.recovery.store", side_effect=OSError("full")):
            self.assertRaises(OSError, self.e.remove_many, [k], plan)
        self.assertIn(k, self.e.handles)
        self.assertTrue(next(iter(plan.files)).exists())

    def test_default_and_stats(self):
        p = parse("magnet:?xt=urn:btih:" + "1" * 40)
        p.save_path = str(self.folder)
        p.total_downloaded = 3 * 1024 * MiB
        p.total_uploaded = 700 * MiB
        k = self.e.add(p, paused=True)
        a = self.task()
        w = Client(self.e)
        try:
            w.tabs.setCurrentWidget(w.stats)
            w.tick()
            self.assertEqual(w.stats.chart.total, (3 * 1024 * MiB, 700 * MiB))
            self.assertTrue(w.stats.include_removed.isChecked())
            self.assertIn("remove", w.ui.tools)
            d = DeleteDialog(w, self.e, [a])
            self.assertFalse(d.check.isChecked())
            d.check.click()
            self.assertEqual(d.paths.count(), 1)
            d.check.click()
            self.assertIsNone(d.plan)
            w.table.setCurrentItem(w.rows[a])
            with patch.object(DeleteDialog, "exec", return_value=DeleteDialog.Rejected):
                w.task("remove")
            self.assertIn(a, self.e.handles)
            with patch.object(DeleteDialog, "exec", return_value=DeleteDialog.Accepted):
                w.task("remove")
            self.assertTrue((self.folder / "game/data.bin").exists())
            self.e.remove_many([k, k])
            w.tick()
            self.assertEqual(w.stats.chart.total, (3 * 1024 * MiB, 700 * MiB))
            w.stats.include_removed.click()
            self.assertEqual(w.stats.chart.total, (0, 0))
        finally:
            w.quit()
        self.e = Engine(self.root, True)
        w = Client(self.e)
        try:
            w.tabs.setCurrentWidget(w.stats)
            self.assertFalse(w.stats.include_removed.isChecked())
            w.stats.include_removed.click()
            self.assertEqual(w.stats.chart.total, (3 * 1024 * MiB, 700 * MiB))
            self.assertFalse(self.e.jobs)
        finally:
            w.quit()

    def test_batch_and_empty_folder(self):
        a = self.task()
        b = self.task(("game/data.bin", "game/two.bin"))
        plan = preview(self.e, [a, b])
        self.assertEqual(len(plan.files), 2)
        self.assertFalse(self.e.remove_many([a, b], plan))
        self.assertFalse((self.folder / "game").exists())
        self.assertTrue(self.folder.exists())

    def test_catalog(self):
        from services.catalog import Catalog, SITES
        from PySide6.QtWidgets import QPushButton

        dlg = Catalog(None)
        with patch("services.catalog.QDesktopServices.openUrl", return_value=True) as open_url:
            for site, button in zip(SITES, dlg.findChildren(QPushButton)):
                button.click()
                self.assertEqual(open_url.call_args.args[0].toString(), site[-1])
            self.assertEqual(open_url.call_count, len(SITES))

    def test_purge_from_dialog_preserves_bytes(self):
        k = self.task()
        self.e.jobs[k]["traffic"] = [3 * 1024 * MiB, 900 * MiB]
        w = Client(self.e)
        try:
            w.tabs.setCurrentWidget(w.stats)
            w.tick()
            w.table.setCurrentItem(w.rows[k])

            def confirm(dialog):
                dialog.check.click()
                dialog.confirm.click()
                return dialog.result()

            with patch.object(DeleteDialog, "exec", confirm):
                w.task("remove")
            self.assertFalse((self.folder / "game/data.bin").exists())
            self.assertEqual(w.stats.chart.total, (3 * 1024 * MiB, 900 * MiB))
        finally:
            w.quit()
        self.e = Engine(self.root, True)
        self.assertEqual(self.e.c["removed_traffic"], [3 * 1024 * MiB, 900 * MiB])
        self.assertFalse(self.e.jobs)
