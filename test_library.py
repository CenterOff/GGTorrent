import unittest, time, threading, shutil
from unittest.mock import patch
from types import SimpleNamespace
import lang, library_views as views, test_removal
from persistence import records, storage_jobs
from client import Client, Preferences, QApplication
from core import lt, identity


class Library(unittest.TestCase):
    setUp = test_removal.Removal.setUp
    tearDown = test_removal.Removal.tearDown
    task = test_removal.Removal.task

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_languages(self):
        e = self.e
        self.addCleanup(lang.install, self.app, 0)
        e.c["language"] = 1
        w = Client(e)
        try:
            w.show()
            self.app.processEvents()
            self.assertEqual(w.actions["settings"].text(), "Settings")
            for i, code in enumerate(lang.CODES):
                lang.install(self.app, i)
                d = Preferences(w, e.c, w.apply_settings)
                d.show()
                self.app.processEvents()
                self.assertEqual(d.values()["language"], 1)
                self.assertEqual(d.values()["dest"], e.c["dest"])
                d.close()
                if i:
                    self.assertNotEqual(lang.tr("Пиры"), "Пиры")
                for cls in (views.History, views.Periods, views.Diagnostics, views.FindData):
                    d = cls(w)
                    d.show()
                    self.app.processEvents()
                    d.close()
                    d.deleteLater()
        finally:
            w.quit()

    def test_archive(self):
        k = self.task()
        j = self.e.jobs[k]
        j["days"] = {}
        records.sample(
            j, SimpleNamespace(download_payload_rate=7, upload_payload_rate=3), (50, 40), (60, 44)
        )
        self.assertEqual(records.periods(self.e.c, 1)[0][1], [10, 4, 7, 3])
        self.assertEqual(records.match(self.e.c, j["hashes"])[0], k)
        self.e.remove_many([k])
        item = records.match(self.e.c, j["hashes"])[1]
        self.assertEqual(identity(lt.parse_magnet_uri(records.magnet(item))), j["hashes"])
        self.assertEqual(records.periods(self.e.c, 2)[0][1], [10, 4, 7, 3])
        self.e.c["include_removed"] = False
        self.assertEqual(records.periods(self.e.c, 0), [])

    def test_find_and_recheck(self):
        k = self.task()
        e = self.e
        e.control(k, "halt")
        base = self.root / "new"
        shutil.copytree(self.folder, base)
        self.assertEqual(
            storage_jobs.scan([base], [("game/data.bin", 32768)], threading.Event()), [base]
        )
        e.c["dest"] = str(base)
        w = Client(e)
        try:
            d = views.FindData(w)
            d.start(folder=str(base))
            for _ in range(100):
                time.sleep(0.02)
                d.poll()
                if d.table.topLevelItemCount():
                    break
            self.assertEqual(d.table.topLevelItemCount(), 1)
            d.table.setCurrentItem(d.table.topLevelItem(0))
            with patch.object(views.QMessageBox, "question", return_value=views.QMessageBox.Yes):
                d.bind()
            for _ in range(160):
                time.sleep(0.025)
                e.update()
                if not (e.relinks or e.checks.waiting or e.checks.active):
                    break
            self.assertFalse(e.checks.active or e.relinks or e.errors)
            self.assertEqual(e.handles[k].status().save_path, str(base))
            self.assertTrue(e.handles[k].status().paused)
            self.assertTrue((self.folder / "game/data.bin").exists())
        finally:
            w.quit()

    def test_disk_queues(self):
        from unittest.mock import MagicMock

        checks = storage_jobs.Checks()
        handles = {}
        for key in "CDE":
            checks.request(key)
            handles[key] = MagicMock()
            handles[key].status.return_value.save_path = key + ":/"
        e = SimpleNamespace(
            handles=handles, jobs={k: dict(paused=False, review=False) for k in handles}, errors={}
        )
        with (
            patch.object(storage_jobs, "physical", side_effect=lambda d: {int(d == "E:")}),
            patch("core.inspect_files"),
        ):
            checks.tick(e)
            self.assertEqual(set(checks.active), {"C", "E"})
            self.assertEqual(checks.waiting, ["D"])
            checks.discard("C")
            checks.tick(e)
            self.assertEqual(set(checks.active), {"D", "E"})

    def test_slow_rotation(self):
        from networking.adaptive import Rotation

        q = Rotation()
        jobs = {k: dict(paused=False, force=False) for k in "ab"}
        s = {
            k: SimpleNamespace(
                download_payload_rate=4096 if k == "a" else 0,
                is_finished=False,
                state=3,
                num_seeds=1,
                paused=k == "b",
            )
            for k in jobs
        }
        self.assertEqual(q.order(jobs, s, 90, 0, 32), ["a", "b"])
        self.assertEqual(q.order(jobs, s, 90, 91, 32), ["b", "a"])
        s["a"].download_payload_rate = 64000
        self.assertEqual(q.order(jobs, s, 90, 92, 32), ["a", "b"])
