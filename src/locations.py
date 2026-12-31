from pathlib import Path
import re, stat
from PySide6.QtCore import QUrl, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QComboBox,
    QLineEdit,
    QHBoxLayout,
    QFormLayout,
    QPushButton,
    QLabel,
    QFileDialog,
    QInputDialog,
    QMessageBox,
    QDialog,
    QDialogButtonBox,
    QVBoxLayout,
    QCheckBox,
)
from core import local_dir

BASE_CATEGORIES = ("Игры", "Приложения", "Фильмы", "Сериалы")


def category_names(engine):
    names = set(engine.c.get("category_paths", {}))
    names.update(j["category"] for j in engine.jobs.values() if j["category"])
    names.update(r["category"] for r in engine.c.get("feeds", []) if r.get("category"))
    existing = {name.casefold() for name in names}
    names.update(name for name in BASE_CATEGORIES if name.casefold() not in existing)
    return sorted(names, key=str.casefold)


def mapping(c, category):
    name = category.strip().casefold()
    return next((k for k in c.get("category_paths", {}) if name and k.casefold() == name), None)


def destination(c, category):
    key = mapping(c, category)
    return c["category_paths"][key] if key else c["dest"]


def save_path(e, category, path, scope):
    if scope == "once":
        return
    category = category.strip()
    if scope != "all" and not category:
        raise ValueError("Укажите категорию")
    if scope == "all":
        e.configure({"dest": str(local_dir(path))})
        return
    old = e.c.get("category_paths", {})
    paths = old.copy()
    key = mapping(e.c, category) or category
    if scope == "clear":
        paths.pop(key, None)
    elif scope == "category":
        paths[key] = str(local_dir(path))
    else:
        raise ValueError("Неизвестный режим сохранения")
    e.c["category_paths"] = paths
    try:
        e.persist()
    except Exception:
        e.c["category_paths"] = old
        raise


def create_child(parent, name):
    base = local_dir(parent)
    if (
        not name.strip()
        or name in (".", "..")
        or name.endswith((".", " "))
        or re.search(r'[<>:"/\\|?*\x00-\x1f\u202a-\u202e\u2066-\u2069]', name)
        or Path(name).is_reserved()
    ):
        raise ValueError("Введите одно допустимое имя папки без пути")
    child = base / name
    try:
        child.mkdir()
    except FileExistsError:
        if not child.is_dir():
            raise ValueError("Файл с таким именем уже существует")
    if (
        child.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
        or child.resolve().parent != base
    ):
        raise ValueError("Нельзя использовать ссылку вместо подпапки")
    return child


def open_folder(path):
    if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(local_dir(path)))):
        raise OSError("Не удалось открыть папку в Проводнике")


def content_folder(base, relative):
    base = local_dir(base)
    current = base
    for part in relative:
        if (
            part in ("", ".", "..")
            or Path(part).anchor
            or len(Path(part).parts) != 1
            or ":" in part
        ):
            raise ValueError("Недопустимый путь")
        child = current / part
        try:
            attr = child.lstat().st_file_attributes
        except FileNotFoundError:
            break
        if attr & stat.FILE_ATTRIBUTE_REPARSE_POINT or not child.resolve().is_relative_to(base):
            raise ValueError("Недопустимая ссылка")
        if not child.is_dir():
            break
        current = child
    return current


def folder_for_task(handle):
    root = local_dir(handle.status().save_path)
    ti = handle.torrent_file()
    if not ti:
        return root
    fs = ti.layout()
    parents = set()
    for i in range(fs.num_files()):
        if fs.file_flags(i) & fs.flag_pad_file:
            continue
        parts = Path(fs.file_path(i)).parts
        if len(parts) < 2:
            return root
        parents.add(parts[0])
        if len(parents) > 1:
            return root
    return content_folder(root, parents)


def safe(dialog, fn):
    try:
        return fn()
    except Exception as ex:
        box = QMessageBox(QMessageBox.Warning, "Папка загрузок", "", parent=dialog)
        box.setTextFormat(Qt.PlainText)
        box.setText(str(ex))
        box.exec()


def create_dialog(dialog, field, suggested=""):
    base = local_dir(field.text().strip())
    name, ok = QInputDialog.getText(
        dialog, "Создать папку", "В " + str(base) + "\nИмя папки", text=suggested
    )
    if ok:
        field.setText(str(create_child(base, name)))


def small_button(row, text, fn):
    b = QPushButton(text)
    b.setAutoDefault(False)
    b.clicked.connect(fn)
    row.addWidget(b)
    return b


class LocationDialog(QDialog):
    def __init__(self, parent, engine, count=0, category=None):
        super().__init__(parent)
        self.e = engine
        self.adding = bool(count)
        self.setWindowTitle("Добавить задач — " + str(count) if count else "Папки загрузок")
        self.resize(675, 360)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        layout.addLayout(form)
        self.category = QComboBox()
        self.category.setEditable(True)
        self.category.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.category.setMinimumContentsLength(20)
        self.category.setInsertPolicy(QComboBox.NoInsert)
        self.category.lineEdit().setPlaceholderText("Без категории")
        self.category.lineEdit().setMaxLength(128)
        self.dest = QLineEdit()
        self.fields = {"dest": self.dest, "category": self.category}
        form.addRow("Категория", self.category)
        form.addRow("Сохранить в", self.dest)
        row = QHBoxLayout()
        form.addRow("", row)
        small_button(row, "Обзор…", self.browse)
        small_button(row, "Создать папку…", lambda: safe(self, self.create))
        small_button(
            row, "Открыть", lambda: safe(self, lambda: open_folder(self.dest.text().strip()))
        )
        self.scope = QComboBox()
        if count:
            self.scope.addItem("Только для этой загрузки", "once")
        self.scope.addItem("Для всех без отдельной привязки", "all")
        self.scope.addItem("Для этой категории", "category")
        if not count:
            self.scope.addItem("Отвязать категорию от папки", "clear")
        form.addRow("Запомнить путь", self.scope)
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.note.setTextFormat(Qt.PlainText)
        form.addRow("", self.note)
        if count:
            self.fields["paused"] = QCheckBox("Добавить на паузе")
            self.fields["paused"].setChecked(engine.c["new_paused"])
            form.addRow("", self.fields["paused"])
            label = QLabel(
                "Пиры видят ваш IP. Для magnet дождитесь метаданных и подтвердите выбор файлов."
            )
            label.setWordWrap(True)
            layout.addWidget(label)
        else:
            layout.addWidget(
                QLabel("Путь применяется к новым задачам. Существующие файлы останутся на месте.")
            )
        layout.addStretch()
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.button(QDialogButtonBox.Ok).setText("Далее" if count else "Сохранить")
        box.button(QDialogButtonBox.Cancel).setText("Отмена")
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        layout.addWidget(box)
        self.category.addItems([""] + category_names(engine))
        initial = (
            category if category is not None else (engine.c["category_default"] if count else "")
        )
        self.category.setCurrentText(initial)
        self.category.setCompleter(None)
        self.manual = False
        self.category.currentTextChanged.connect(self.choose)
        self.dest.textEdited.connect(self.edited)
        self.scope.currentIndexChanged.connect(self.describe)
        self.choose(initial)

    def choose(self, name):
        key = mapping(self.e.c, name)
        if key or not name.strip() or not self.manual:
            self.dest.setText(destination(self.e.c, name))
            self.manual = False
        scope = (
            "category"
            if name.strip() and (not self.adding or self.manual)
            else ("once" if self.adding else "all")
        )
        self.scope.setCurrentIndex(self.scope.findData(scope))
        self.describe()

    def edited(self, *args):
        self.manual = True
        if self.category.currentText().strip():
            self.scope.setCurrentIndex(self.scope.findData("category"))
        self.describe()

    def describe(self, *args):
        name = self.category.currentText().strip()
        key = mapping(self.e.c, name)
        scope = self.scope.currentData()
        if scope == "clear":
            msg = "Категория снова будет использовать общую папку."
        elif scope == "all":
            msg = "Общая папка для новых задач. Сохранённые пути категорий имеют приоритет."
        elif scope == "category":
            msg = (
                "Новые задачи категории «" + name + "» получат эту папку."
                if name
                else "Введите название категории."
            )
        else:
            msg = (
                "Подставлена папка категории «" + key + "»."
                if key and not self.manual
                else "Сохранённые пути не изменятся."
            )
        self.note.setText(msg)

    def browse(self):
        path = QFileDialog.getExistingDirectory(self, "Выберите папку", self.dest.text())
        if path:
            self.dest.setText(path)
            self.edited()

    def create(self):
        before = self.dest.text()
        create_dialog(self, self.dest, self.category.currentText().strip())
        if self.dest.text() != before:
            self.edited()

    def values(self):
        return dict(
            category=self.category.currentText().strip(),
            dest=self.dest.text().strip(),
            paused=self.fields["paused"].isChecked() if self.adding else False,
        )

    def commit(self):
        v = self.values()
        scope = self.scope.currentData()
        if scope == "category" and not v["category"]:
            raise ValueError("Введите название категории")
        if scope == "clear":
            if not mapping(self.e.c, v["category"]):
                raise ValueError("У этой категории нет сохранённого пути")
        else:
            local_dir(v["dest"])
        if not self.adding:
            save_path(self.e, v["category"], v["dest"], scope)
        super().accept()

    def accept(self):
        safe(self, self.commit)
