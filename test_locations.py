from unittest import TestCase
from unittest.mock import patch
from pathlib import Path
import tempfile
from client import Client, Engine, QApplication
from locations import create_child, content_folder, destination, save_path, LocationDialog
from services.subscriptions import add_entry

MAGNET = "magnet:?xt=urn:btih:"


class LocationsTest(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        self.e = Engine(self.root, True)
        self.e.configure({"dest": str(self.root)})
        self.w = Client(self.e)

    def tearDown(self):
        self.w.quit()
        self.temp.cleanup()

    def test_create_and_restore(self):
        def confirm(d):
            d.category.setEditText("Видео")
            with patch("locations.QInputDialog.getText", return_value=("Мои фильмы", True)):
                d.create()
            self.assertEqual(d.scope.currentData(), "category")
            d.fields["paused"].setChecked(True)
            d.commit()
            return d.result()

        with (
            patch.object(LocationDialog, "exec", confirm),
            patch.object(self.w, "safe", lambda fn, *args: fn()),
        ):
            self.w.sources([MAGNET + "a" * 40, MAGNET + "b" * 40])
        child = self.root / "Мои фильмы"
        self.assertTrue(child.is_dir())
        self.assertEqual(len(self.e.handles), 2)
        for h in self.e.handles.values():
            self.assertEqual(Path(h.status().save_path), child)
        self.assertEqual(destination(self.e.c, "видео"), str(child))
        self.w.quit()
        self.e = Engine(self.root, True)
        self.w = Client(self.e)
        d = LocationDialog(self.w, self.e, 1)
        self.assertEqual(d.dest.text(), str(self.root))
        d.category.setCurrentText("Видео")
        self.assertEqual(d.dest.text(), str(child))
        d.category.setCurrentText("")
        self.assertEqual(d.dest.text(), str(self.root))
        d.reject()
        save_path(self.e, "Видео", "", "clear")
        self.assertEqual(destination(self.e.c, "Видео"), str(self.root))
        for h in self.e.handles.values():
            self.assertEqual(Path(h.status().save_path), child)

    def test_global_category_rss(self):
        global_dir = create_child(self.root, "Все")
        custom = create_child(self.root, "Образы")
        save_path(self.e, "", global_dir, "all")
        save_path(self.e, "Linux", custom, "category")
        save_path(self.e, "Linux", global_dir, "once")
        self.assertEqual(destination(self.e.c, "Работа"), str(global_dir))
        self.assertEqual(destination(self.e.c, "Linux"), str(custom))
        key = add_entry(self.e, dict(category="Linux", mode=1), MAGNET + "c" * 40)
        actual = Path(self.e.handles[key].status().save_path)
        self.assertTrue(actual.is_dir())
        self.assertEqual(actual.parent, custom)
        self.w.tick()
        self.w.table.setCurrentItem(self.w.rows[key])
        with patch("client.open_folder") as op:
            self.w.actions["open"].trigger()
            op.assert_called_once_with(actual)

    def test_safe_paths(self):
        for name in ("..", "a/b", "C:bad", "AUX", "foo.", "nul.txt", "x\\y", "x?y"):
            self.assertRaises(ValueError, create_child, self.root, name)
        self.assertRaises(ValueError, save_path, self.e, "", self.root, "category")
        self.assertRaises(ValueError, save_path, self.e, "ABC", self.root / "missing", "category")
        sub = create_child(self.root, "Вложенная")
        self.assertEqual(content_folder(self.root, ["Вложенная", "Ещё нет"]), sub)
        self.assertRaises(ValueError, content_folder, self.root, [".."])

    def test_builtin_categories(self):
        self.w.tick()
        d = LocationDialog(self.w, self.e, 1)
        for name in ("Игры", "Приложения", "Фильмы", "Сериалы"):
            self.assertIn(("Категории", name), self.w.sidebar.nodes)
            self.assertGreater(d.category.findText(name), 0)
            d.category.setCurrentText(name)
            self.assertEqual(d.dest.text(), str(self.root))
            self.assertFalse((self.root / name).exists())
        games = create_child(self.root, "Games")
        save_path(self.e, "игры", games, "category")
        manager = LocationDialog(self.w, self.e)
        manager.category.setCurrentText("игры")
        self.assertEqual(manager.dest.text(), str(games))
        self.assertEqual(manager.category.findText("Игры"), -1)

    def test_manager(self):
        d = LocationDialog(self.w, self.e)
        d.category.setEditText("Обложки")
        with patch("locations.QInputDialog.getText", return_value=("Обложки", True)):
            d.create()
        d.commit()
        self.w.tick()
        self.assertIn(("Категории", "Обложки"), self.w.sidebar.nodes)
        with patch("client.open_folder") as op:
            self.w.open_sidebar(self.w.sidebar.nodes["Категории", "Обложки"])
            op.assert_called_once_with(str(self.root / "Обложки"))
