from pathlib import Path
import tempfile, time, unittest
from unittest.mock import patch
import libtorrent as lt
import task_icons as icons
from client import QApplication, Client, Engine


class Icons(unittest.TestCase):
    def test_order(self):
        names = [
            "Game/setup.exe",
            "Game/app.ico",
            "Game/Icons/Game.ico",
            "Game/bin/Game.exe",
            "Game/redist/vcredist.exe",
            "Game/unins000.exe",
        ]
        ordered = sorted((icons.rank(n, "Game"), n) for n in names if icons.rank(n, "Game"))
        self.assertEqual([n for _, n in ordered], names[:4][::-1])

    def test_worker(self):
        app = QApplication.instance() or QApplication([])
        for name in ["assets/drive.ico", "dist/GGTorrent/GGTorrent.exe"]:
            p = Path(name).resolve()
            if not p.exists():
                continue
            self.assertEqual(len(icons.extract([str(p)])), icons.PIXELS)

    def test_verified_files_only(self):
        class Handle:
            piece_granularity = 1

            def file_progress(self, flags):
                return [9, 10, 10, 10]

            def get_file_priorities(self):
                return [1, 0, 1, 1]

        with tempfile.TemporaryDirectory() as root:
            data = Path(root) / "game.exe"
            data.write_bytes(b"0" * 10)
            options = [
                (0, "game.exe", 10),
                (1, "game.exe", 10),
                (2, "../game.exe", 10),
                (3, "game.exe", 10),
            ]
            with patch.object(icons, "extract", return_value=b"X") as extract:
                _, stamp, _ = icons.probe(Handle(), root, options, ())
                self.assertEqual(len(stamp), 1)
                icons.probe(Handle(), root, options, stamp)
                extract.assert_called_once_with([str(data)])
            (Path(root) / "other.exe").hardlink_to(data)
            self.assertIsNone(icons.local_file(root, "game.exe", 10))

    def test_better_file_becomes_ready(self):
        class Handle:
            piece_granularity = 1
            done = 0

            def file_progress(self, flags):
                return [self.done, 10]

            def get_file_priorities(self):
                return [1, 1]

        h = Handle()
        with tempfile.TemporaryDirectory() as root:
            for name in ("Game.exe", "setup.exe"):
                (Path(root) / name).write_bytes(b"0" * 10)
            options = [(0, "Game.exe", 10), (1, "setup.exe", 10)]
            with patch.object(icons, "extract", side_effect=lambda paths: Path(paths[0]).name):
                _, stamp, first = icons.probe(h, root, options, ())
                self.assertEqual(first, "setup.exe")
                h.done = 10
                _, _, second = icons.probe(h, root, options, stamp)
                self.assertEqual(second, "Game.exe")

    def test_real_task(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "Game"
            folder.mkdir()
            path = folder / "Game.ico"
            path.write_bytes(Path("assets/drive.ico").read_bytes())
            files = []
            files.append(lt.create_file_entry("Game/Game.ico", path.stat().st_size))
            tor = lt.create_torrent(files, 16384, lt.create_torrent.v1_only)
            lt.set_piece_hashes(tor, tmp)
            p = lt.add_torrent_params()
            p.ti = lt.torrent_info(tor.generate())
            p.save_path = tmp
            e = Engine(root, True)
            key = e.add(p)
            w = Client(e)
            try:
                end = time.monotonic() + 9
                while key not in w.task_icons.icons and time.monotonic() < end:
                    app.processEvents()
                    w.tick()
                    time.sleep(0.08)
                self.assertIn(key, w.task_icons.icons)
                self.assertEqual(w.rows[key].icon(1).cacheKey(), w.task_icons.icons[key].cacheKey())
                w.table.setCurrentItem(w.rows[key])
                w.tick()
                self.assertFalse(w.ui.inspector.u.mark.pixmap().isNull())
            finally:
                w.quit()

    def test_icon_first_preserves_user_selection_and_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Game").mkdir()
            fs = []
            for name in ("data.bin", "Game.exe", "Game.ico"):
                (root / "Game" / name).write_bytes(b"1" * 16384)
                fs.append(lt.create_file_entry("Game/" + name, 16384))
            tor = lt.create_torrent(fs, 16384, lt.create_torrent.v1_only)
            lt.set_piece_hashes(tor, tmp)
            p = lt.add_torrent_params()
            p.ti = lt.torrent_info(tor.generate())
            dest = root / "download"
            dest.mkdir()
            p.save_path = str(dest)
            p.file_priorities = [4, 0, 1]
            e = Engine(root, True)
            k = e.add(p)
            h = e.handles[k]
            try:
                end = time.monotonic() + 3
                while time.monotonic() < end:
                    e.update()
                    if int(h.status().state) == 3 and k not in e.saving:
                        break
                    time.sleep(0.025)
                self.assertEqual(h.get_piece_priorities(), [4, 0, 7])
                self.assertEqual(h.get_file_priorities(), [4, 0, 1])
                e.control(k, "pause")
                self.assertEqual(h.get_piece_priorities(), [4, 0, 1])
                e.control(k, "resume")
                e.update()
                self.assertEqual(h.get_piece_priorities(), [4, 0, 7])
            finally:
                e.shutdown()
            saved = lt.read_resume_data((root / (k + ".resume")).read_bytes())
            self.assertEqual(saved.file_priorities, [4, 0, 1])
            self.assertNotIn(7, saved.piece_priorities)

    def test_open_for_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "download.ico"
            path.write_bytes(Path("assets/drive.ico").read_bytes())
            with path.open("r+b"):
                self.assertEqual(len(icons.extract([str(path)])), icons.PIXELS)
