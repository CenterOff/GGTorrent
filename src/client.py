from activity import Graph, Statistics, Journal
import task_icons
from networking import direct, route_health
import skin, remote, windows_app, automation, updater, removal
from services import catalog
from panels import Preferences, Sidebar, STATES
from PySide6.QtCore import QEvent
from core import *
import lang, library_views
from persistence import records
from lang import tr
from locations import (
    category_names,
    LocationDialog,
    folder_for_task,
    content_folder,
    open_folder,
    save_path,
    mapping,
    destination,
)
from PySide6.QtCore import Qt, QTimer, QUrl, QThread, Signal
from PySide6.QtGui import QAction, QDesktopServices, QColor, QPainter, QPen, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QDialog,
    QDialogButtonBox,
    QVBoxLayout,
    QHBoxLayout,
    QFormLayout,
    QLineEdit,
    QComboBox,
    QSpinBox,
    QDoubleSpinBox,
    QCheckBox,
    QPushButton,
    QLabel,
    QTreeWidget,
    QTreeWidgetItem,
    QAbstractItemView,
    QTabWidget,
    QSplitter,
    QMenu,
    QMessageBox,
    QInputDialog,
    QFileDialog,
    QPlainTextEdit,
    QSystemTrayIcon,
    QStyle,
    QScrollArea,
)
from collections import deque
import shutil

ROLE = Qt.ItemDataRole.UserRole


def size(n):
    for unit in ("Б", "КиБ", "МиБ", "ГиБ", "ТиБ"):
        if abs(n) < 1024 or unit == "ТиБ":
            return lang.quantity(lang.decimal(n) + " " + tr(unit))
        n /= 1024


def rate(n):
    return size(n) + tr("/с") if n else "—"


def progress_text(s, review=False):
    if s.state == lt.torrent_status.checking_resume_data:
        return tr("Проверка…")
    if s.state == lt.torrent_status.checking_files and s.paused:
        return tr("Перепроверить")
    return f"{0 if review else s.progress:.1%}"


def eta(s):
    if s.is_finished or not s.download_payload_rate:
        return "—"
    n = int(max(0, s.total_wanted - s.total_wanted_done) / s.download_payload_rate)
    return f"{n // 3600:02}:{n // 60 % 60:02}:{n % 60:02}"


def button(layout, text, fn):
    b = QPushButton(text)
    b.clicked.connect(lambda: fn())
    layout.addWidget(b)
    return b


def line(layout):
    row = QHBoxLayout()
    layout.addLayout(row)
    return row


def tree(labels, widths):
    t = QTreeWidget()
    t.setColumnCount(len(labels))
    t.setHeaderLabels(labels)
    t.setRootIsDecorated(False)
    t.setUniformRowHeights(True)
    t.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
    t.header().setStretchLastSection(False)
    t.header().setSectionsMovable(True)
    for i, w in enumerate(widths):
        t.setColumnWidth(i, w)
    return t


class Row(QTreeWidgetItem):
    def __lt__(self, other):
        c = self.treeWidget().sortColumn()
        a, b = self.data(c, ROLE + 1), other.data(c, ROLE + 1)
        if a is not None and b is not None:
            return a < b
        return super().__lt__(other)


def buttons(d, layout, ok="Применить"):
    box = QDialogButtonBox(
        QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
    )
    box.button(QDialogButtonBox.StandardButton.Ok).setText(ok)
    box.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")
    box.accepted.connect(d.accept)
    box.rejected.connect(d.reject)
    layout.addWidget(box)


class Form(QDialog):
    def __init__(self, parent, title, c, rows):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(690, 540)
        layout = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        widget = QWidget()
        scroll.setWidget(widget)
        layout.addWidget(scroll)
        form = QFormLayout(widget)
        self.fields = {}
        for k, name in rows:
            if k is None:
                form.addRow(QLabel(name))
                continue
            v = c[k]
            if k == "bind":
                w = QComboBox()
                w.addItem("Все интерфейсы", "")
                for ip, n in interfaces():
                    w.addItem(n + " — " + ip, ip)
                if w.findData(v) < 0:
                    w.addItem("Недоступен — " + v, v)
                w.setCurrentIndex(w.findData(v))
            elif type(v) == bool:
                w = QCheckBox()
                w.setChecked(v)
            elif k == "ratio":
                w = QDoubleSpinBox()
                w.setRange(0, 10000)
                w.setValue(v)
            elif type(v) == int:
                w = QSpinBox()
                w.setRange(
                    1 if k in ("downloads", "seeds", "connections") else 0,
                    dict(
                        start=23, end=23, port=65535, connections=5000, downloads=999, seeds=999
                    ).get(k, 2000000),
                )
                w.setValue(v)
            else:
                w = QLineEdit(v)
                w.setMaxLength(1024)
            self.fields[k] = w
            if k == "dest":
                row = QHBoxLayout()
                row.addWidget(w)
                button(row, "…", lambda: self.browse())
                form.addRow(name, row)
            else:
                form.addRow(name, w)
        buttons(self, layout)
        self.resize(560, min(730, 100 + len(rows) * 36))

    def browse(self):
        w = self.fields["dest"]
        folder = QFileDialog.getExistingDirectory(self, "Папка загрузок", w.text())
        if folder:
            w.setText(folder)

    def values(self):
        return {
            k: w.currentData()
            if isinstance(w, QComboBox)
            else w.isChecked()
            if isinstance(w, QCheckBox)
            else w.text().strip()
            if isinstance(w, QLineEdit)
            else w.value()
            for k, w in self.fields.items()
        }


class FileTree:
    def __init__(self, t, rows, priorities=None):
        self.t = t
        self.leaves = {}
        self.folders = {}
        self.sizes = {}
        t.clear()
        t.setRootIsDecorated(True)
        t.setIndentation(19)
        root = t.invisibleRootItem()
        style = t.style()
        icon = skin.icon("open", skin.BLUE)

        entries = [(Path(name).parts, i, n) for i, name, n in rows]
        for parts, i, n in sorted(
            entries,
            key=lambda x: tuple((j == len(x[0]) - 1, k.casefold(), k) for j, k in enumerate(x[0])),
        ):
            parent = root
            for depth in range(1, len(parts)):
                key = parts[:depth]
                if key not in self.folders:
                    r = QTreeWidgetItem(parent, [key[-1]])
                    r.setIcon(0, icon)
                    r.setFlags(r.flags() | Qt.ItemIsAutoTristate | Qt.ItemIsUserCheckable)
                    self.folders[key] = r
                    self.sizes[key] = 0
                parent = self.folders[key]
                self.sizes[key] += n
            item = QTreeWidgetItem(parent, [parts[-1], size(n)])
            item.setIcon(0, skin.file_icon(item.text(0)))
            item.setData(0, ROLE, i)
            item.setCheckState(0, Qt.Checked if not priorities or priorities[i] else Qt.Unchecked)
            self.leaves[i] = item, n
        for key, r in self.folders.items():
            r.setText(1, size(self.sizes[key]))
        t.expandToDepth(0)

    def checked(self, base, count):
        p = [0] * count
        for i, (r, n) in self.leaves.items():
            if r.checkState(0) == Qt.Checked:
                p[i] = (base[i] if base else 0) or 4
        return p

    def selected(self):
        stack = self.t.selectedItems()
        result = set()
        while stack:
            r = stack.pop()
            if r.childCount():
                stack.extend(r.child(j) for j in range(r.childCount()))
            else:
                result.add(r.data(0, ROLE))
        return result

    def update(self, data, priorities, sync):
        labels = {0: "Пропустить", 1: "Низкий", 4: "Обычный", 7: "Высокий"}
        for i, (r, n) in self.leaves.items():
            if sync:
                r.setCheckState(0, Qt.Checked if priorities[i] else Qt.Unchecked)
            r.setText(2, f"{data[i] / max(n, 1):.1%}")
            r.setText(3, labels.get(priorities[i], str(priorities[i])))
        totals = {}
        for key, r in reversed(self.folders.items()):
            done = 0
            values = set()
            for j in range(r.childCount()):
                child = r.child(j)
                i = child.data(0, ROLE)
                done += data[i] if i is not None else totals[key + (child.text(0),)]
                values.add(child.text(3))
            totals[key] = done
            r.setText(2, f"{done / max(1, self.sizes[key]):.1%}")
            r.setText(3, values.pop() if len(values) == 1 else "Разные")


class Files(QDialog):
    def __init__(self, parent, ti, path, priorities=None):
        super().__init__(parent)
        self.setWindowTitle("Содержимое раздачи")
        self.resize(940, 590)
        v = QVBoxLayout(self)
        self.path = Path(path)
        self.rows = inspect_files(ti, path)
        self.count = ti.num_files()
        self.base = priorities
        self.msg = QLabel()
        v.addWidget(self.msg)
        self.t = tree(["Файлы и папки", "Размер"], [625, 130])
        v.addWidget(self.t)
        self.model = FileTree(self.t, self.rows, priorities)
        if parent and parent.e.c["expand_files"]:
            self.t.expandAll()
        self.delay = QTimer(self)
        self.delay.setSingleShot(True)
        self.delay.timeout.connect(self.total)
        self.t.itemChanged.connect(lambda *_: self.delay.start(0))
        row = line(v)
        button(row, "Выбрать всё", lambda: self.select(True))
        button(row, "Снять выбор", lambda: self.select(False))
        row.addStretch()
        button(row, "Развернуть всё", self.t.expandAll)
        button(row, "Свернуть всё", self.t.collapseAll)
        self.free = shutil.disk_usage(path).free
        self.total()
        buttons(self, v, "Подтвердить выбор")

    @property
    def priorities(self):
        return self.model.checked(self.base, self.count)

    def select(self, on):
        self.t.blockSignals(True)
        for i in range(self.t.topLevelItemCount()):
            self.t.topLevelItem(i).setCheckState(0, Qt.Checked if on else Qt.Unchecked)
        self.t.blockSignals(False)
        self.total()

    def total(self):
        p = self.priorities
        n = sum(length for i, _, length in self.rows if p[i])
        self.msg.setText(
            f"Выбрано файлов {sum(bool(v) for v in p)} из {len(self.rows)}   •   {size(n)}   •   Свободно {size(self.free)}"
        )

    def accept(self):
        p = self.priorities
        if not any(p):
            QMessageBox.warning(self, "Файлы", "Выберите хотя бы один файл.")
            return
        if any(
            p[i] and not (self.base and self.base[i]) and (self.path / name).exists()
            for i, name, _ in self.rows
        ):
            if (
                QMessageBox.question(
                    self,
                    "Проверка",
                    "Файлы с такими именами уже есть. Несовпадающие данные могут быть перезаписаны. Продолжить?",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No,
                )
                != QMessageBox.Yes
            ):
                return
        super().accept()


class Maker(QThread):
    result = Signal(str)

    def run(self):
        try:
            fs = []
            src = self.src
            for f in src.rglob("*") if src.is_dir() else [src]:
                if f.is_symlink() or f.is_junction():
                    raise ValueError("Исключите ссылки из источника")
                if f.is_file() and f.resolve() != self.out.resolve():
                    fs.append(
                        lt.create_file_entry(str(f.relative_to(src.parent)), f.stat().st_size)
                    )
            t = lt.create_torrent(fs, 0, lt.create_torrent.v1_only)
            t.set_creator("GGTorrent")
            if self.tracker:
                t.add_tracker(self.tracker)
            lt.set_piece_hashes(t, str(src.parent))
            with self.out.open("xb") as f:
                f.write(lt.bencode(t.generate()))
            self.result.emit("Создано " + str(self.out))
        except Exception as e:
            self.result.emit("Ошибка создания — " + str(e))


JOB = [
    ("alias", "Название в списке"),
    ("category", "Категория"),
    ("tag", "Метки"),
    ("down", "Лимит ↓ КиБ/с"),
    ("up", "Лимит ↑ КиБ/с"),
    ("ratio", "Рейтинг (0 — общий)"),
    ("seq", "Последовательно"),
    ("force", "Вне очереди"),
]


class Client(QMainWindow):
    exited = Signal()
    artwork_changed = Signal(str)

    def __init__(self, e):
        super().__init__()
        lang.install(QApplication.instance(), e.c.get("language", 0))
        skin.install(QApplication.instance())
        self.e = e
        self.remote = None
        self.services = automation.Services(self)
        self.task_icons = task_icons.Cache()
        self.rows = {}
        self.status = {}
        self.detail_key = None
        self.seq = 0
        self.quitting = False
        self.maker = None
        self.setWindowTitle("GGTorrent")
        self.resize(1250, 760)
        self.setMinimumSize(830, 490)
        self.setAcceptDrops(True)
        self.setWindowIcon(QApplication.windowIcon())
        self.tray = QSystemTrayIcon(self.windowIcon(), self)
        self.tray.setToolTip("GGTorrent")
        self.tray.activated.connect(self.tray_activated)
        traymenu = QMenu(self)
        self.tray.setContextMenu(traymenu)
        if QApplication.platformName() != "offscreen":
            self.tray.show()
        self.actions = {}

        def act(menu, key, title, fn, shortcut=""):
            a = QAction(tr(title), self)
            if shortcut:
                a.setShortcut(QKeySequence(shortcut))
            a.triggered.connect(lambda: self.safe(fn))
            self.actions[key] = a
            menu.addAction(a)

        file = self.menuBar().addMenu("Файл")
        act(file, "file", "＋ Торрент", self.files, "Ctrl+O")
        act(file, "magnet", "＋ Magnet", self.magnet, "Ctrl+M")
        act(
            file,
            "catalog",
            "Официальные источники торрентов…",
            lambda: catalog.Catalog(self).exec(),
        )
        act(file, "make", "Создать .torrent", self.create, "Ctrl+N")
        act(file, "copy", "Копировать magnet", self.copy, "Ctrl+Shift+C")
        act(file, "quit", "Выход", self.quit, "Ctrl+Q")
        self.tasks = self.menuBar().addMenu("Задачи")
        for k, title, sc in [
            ("resume", "Продолжить", "Ctrl+R"),
            ("pause", "Пауза", "Ctrl+P"),
            ("force_start", "Принудительно запустить", "Ctrl+Shift+F"),
            ("halt", "Принудительно остановить", "Ctrl+Shift+S"),
            ("up", "Выше", "Alt+Up"),
            ("down", "Ниже", "Alt+Down"),
            ("choose", "Выбор файлов", "Ctrl+E"),
            ("properties", "Свойства", "Alt+Return"),
            ("open", "Открыть папку загрузки", "Ctrl+Alt+O"),
            ("move", "Переместить данные", ""),
            ("check", "Перепроверить", ""),
            ("announce", "Обновить трекеры", ""),
            ("remove", "Удалить", "Delete"),
        ]:
            act(self.tasks, k, title, lambda k=k: self.task(k), sc)
        for attr, name in [("category", "Назначить категорию"), ("tag", "Назначить метки")]:
            act(self.tasks, attr, name, lambda attr=attr: self.classify(attr))
        act(
            self.tasks,
            "find_data",
            "Найти скачанные файлы…",
            lambda: library_views.open_view(self, library_views.FindData),
        )
        self.tasks.addAction(self.actions["copy"])
        tools = self.menuBar().addMenu("Управление")
        act(tools, "stop", "Приостановить все", lambda: self.task("pause", True), "Ctrl+Shift+P")
        act(tools, "go", "Продолжить все", lambda: self.task("resume", True), "Ctrl+Shift+R")
        act(tools, "halt_all", "Принудительно остановить все", lambda: self.task("halt", True))
        act(
            tools,
            "past",
            "История загрузок",
            lambda: library_views.open_view(self, library_views.History),
            "Ctrl+H",
        )
        act(
            tools,
            "periods",
            "Статистика трафика",
            lambda: library_views.open_view(self, library_views.Periods),
        )
        act(
            tools,
            "diagnose",
            "Диагностика скорости",
            lambda: library_views.open_view(self, library_views.Diagnostics),
        )
        act(tools, "speed", "Лимиты и замер канала", lambda: self.settings(True), "Ctrl+B")
        act(tools, "quiet", "Тихий режим", self.quiet, "Ctrl+L")
        self.actions["quiet"].setCheckable(True)
        self.actions["quiet"].setChecked(e.c["alt"])
        act(tools, "restore_tasks", "Повторить восстановление задач", self.restore_tasks)
        act(tools, "locations", "Папки загрузок и категории", self.locations, "Ctrl+Alt+D")
        act(tools, "rss", "RSS и автоматизация", lambda: self.services.open(False), "Ctrl+Alt+R")
        act(tools, "updates", "Обновления", lambda: self.services.open(True))
        act(
            tools,
            "phone",
            "Управление с телефона",
            lambda: remote.panel(self, interfaces),
            "Ctrl+Shift+M",
        )
        act(
            tools,
            "windows",
            "Открывать .torrent и magnet в Windows…",
            lambda: windows_app.register(self),
        )
        act(tools, "about", "О GGTorrent и лицензиях", self.about)
        act(tools, "settings", "Настройки", self.settings, "Ctrl+,")
        act(traymenu, "show", "Открыть", self.restore)
        traymenu.setDefaultAction(self.actions["show"])
        self.tray_rates = traymenu.addAction("GGTorrent")
        self.tray_rates.setEnabled(False)
        for group in [
            ("file", "magnet"),
            ("go", "stop", "halt_all"),
            ("quiet", "speed", "settings"),
            ("quit",),
        ]:
            traymenu.addSeparator()
            for k in group:
                traymenu.addAction(self.actions[k])
        bar = self.addToolBar("Команды")
        self.bar = bar
        self.last_errors = {}
        bar.setMovable(False)
        for k in (
            "file",
            "magnet",
            "resume",
            "pause",
            "up",
            "down",
            "choose",
            "properties",
            "quiet",
            "settings",
        ):
            bar.addAction(self.actions[k])
        widget = QWidget()
        self.setCentralWidget(widget)
        layout = QVBoxLayout(widget)
        top = line(layout)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Поиск по названию, категории, метке или пути")
        self.search.setClearButtonEnabled(True)
        top.addWidget(self.search)
        act(tools, "search", "Поиск", self.search.setFocus, "Ctrl+F")

        split = QSplitter(Qt.Vertical)
        outer = QSplitter(Qt.Horizontal)
        self.sidebar = Sidebar()
        outer.addWidget(self.sidebar)
        outer.addWidget(split)
        outer.setCollapsible(0, False)
        outer.setCollapsible(1, False)
        outer.setSizes([205, 1045])
        layout.addWidget(outer, 1)
        self.outer = outer
        self.table = tree(
            [
                "№",
                "Название",
                "Статус",
                "Сиды",
                "Пиры",
                "Готово",
                "Размер",
                "↓",
                "↑",
                "Осталось",
                "Рейтинг",
                "Категория",
                "Метки",
                "Получено",
                "Отдано",
                "Путь",
            ],
            [48, 252, 116, 76, 76, 78, 99, 110, 110, 92, 76, 110, 110, 100, 100, 330],
        )
        split.addWidget(self.table)
        self.columns = self.menuBar().addMenu("Столбцы")
        for i in range(1, self.table.columnCount()):
            action = self.columns.addAction(self.table.headerItem().text(i))
            action.setCheckable(True)
            action.setChecked(i not in e.c.get("hidden_columns", []))
            self.table.setColumnHidden(i, not action.isChecked())
            action.toggled.connect(lambda visible, i=i: self.column(i, visible))
        self.table.setSortingEnabled(True)
        self.table.sortItems(0, Qt.AscendingOrder)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(
            lambda p: self.tasks.popup(self.table.viewport().mapToGlobal(p))
        )
        self.table.itemDoubleClicked.connect(
            lambda _, column: self.safe(
                lambda: self.task("open") if column == 15 else self.double_click()
            )
        )
        self.tabs = QTabWidget()
        split.addWidget(self.tabs)
        split.setSizes([385, 215])
        self.summary = QPlainTextEdit()
        self.summary.setReadOnly(True)
        self.tabs.addTab(self.summary, "Сведения")
        self.content = tree(["Файл", "Размер", "Получено", "Приоритет"], [610, 120, 110, 130])
        self.content_dirty = False
        self.content.itemChanged.connect(self.mark_content)
        self.content.setContextMenuPolicy(Qt.ActionsContextMenu)
        self.content.addAction("Открыть в Проводнике", lambda: self.safe(self.open_content))
        self.content.itemDoubleClicked.connect(
            lambda item, _: self.safe(self.open_content) if not item.childCount() else None
        )
        self.peers = tree(
            ["Адрес", "Тип", "Клиент", "Готово", "↓", "↑", "RTT, мс", "Ошибки"],
            [218, 80, 190, 85, 110, 110, 90, 90],
        )
        self.trackers = tree(
            ["Трекер", "Уровень", "Проверен", "Сиды", "Пиры"], [445, 95, 115, 100, 100]
        )
        for t, title, commands in [
            (
                self.content,
                "Файлы",
                [("Пропустить", 0), ("Низкий", 1), ("Обычный", 4), ("Высокий", 7)],
            ),
            (self.peers, "Пиры", []),
            (
                self.trackers,
                "Трекеры",
                [("Добавить", "add"), ("Убрать", "del"), ("Обновить", "refresh")],
            ),
        ]:
            page = QWidget()
            box = QVBoxLayout(page)
            box.addWidget(t)
            if commands:
                row = line(box)
                if t is self.content:
                    self.apply_files = button(
                        row, "Применить выбор", lambda: self.safe(self.apply_content)
                    )
                    self.apply_files.setEnabled(False)
                for label, op in commands:
                    button(row, label, lambda op=op: self.safe(lambda: self.detail_action(op)))
                row.addStretch()
            self.tabs.addTab(page, title)
        self.graph = Graph()
        self.graph.diagnose.clicked.connect(self.actions["diagnose"].trigger)
        self.tabs.addTab(self.graph, "Скорость")
        self.log = Journal()
        self.tabs.addTab(self.log, "Журнал")
        self.table.itemSelectionChanged.connect(self.changed)
        self.tabs.currentChanged.connect(self.changed)
        self.sidebar.currentItemChanged.connect(self.filter_rows)
        self.sidebar.itemDoubleClicked.connect(
            lambda item, _: self.safe(lambda: self.open_sidebar(item))
        )
        self.stats = Statistics()
        self.stats.periods.clicked.connect(self.actions["periods"].trigger)
        self.stats.include_removed.setChecked(e.c.get("include_removed", True))
        self.stats.include_removed.clicked.connect(
            lambda state: self.safe(lambda: self.count_removed(state))
        )
        self.tabs.addTab(self.stats, "Статистика")
        self.started = time.monotonic()
        self.ui = skin.Workspace(self, split, top)
        from presentation.channel_ui import Badge

        self.route_health = route_health.Monitor()
        from presentation.route_ui import RouteButton

        self.route_button = RouteButton(self)
        self.route_button.clicked.connect(lambda: self.settings(connection=True))
        self.statusBar().addPermanentWidget(self.route_button)
        self.game_badge = Badge(self)
        self.statusBar().addPermanentWidget(self.game_badge)
        self.limit_button = QPushButton("Лимиты")
        self.limit_button.clicked.connect(lambda: self.settings(True))
        self.limit_button.setAccessibleDescription("Открыть лимиты и замер скорости · Ctrl+B")
        self.statusBar().addPermanentWidget(self.limit_button)
        for key, command in [("resume", "force_start"), ("pause", "halt")]:
            b = self.ui.tools[key]
            b.setContextMenuPolicy(Qt.ActionsContextMenu)
            b.addAction(self.actions[command])
            self.ui.hints[key].sync()
        self.tabs.currentChanged.connect(lambda _: self.show_stats())
        self.apply_view()
        self.search.textChanged.connect(self.filter_rows)
        self.timer = QTimer(self)
        self.timer.timeout.connect(lambda: self.safe(self.tick, True))
        self.timer.start(1000)
        self.record(
            "Веб-сервер, автозапуск файлов, UPnP, NAT-PMP, LSD и веб-сиды отключены. Пиры видят ваш IP."
        )
        self.tick()

    def about(self):
        folder = Path(__file__).parent / "licenses"
        if not folder.exists():
            folder = Path(__file__).parent / "notices"
        dialog = QMessageBox(
            QMessageBox.Information,
            "О программе",
            f"GGTorrent {updater.VERSION} · Windows x64\nlibtorrent 2.1.3 · Qt / PySide6 / Shiboken6 6.12.1 (LGPLv3)\nGPL-3.0-only · Альфа-версия без гарантий.",
            parent=self,
        )
        show = dialog.addButton("Лицензии", QMessageBox.ActionRole)
        dialog.addButton(QMessageBox.Close)
        dialog.exec()
        if dialog.clickedButton() == show:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def record(self, msg, failed=False):
        self.log.appendPlainText(
            time.strftime("%H:%M:%S ") + str(msg), failed or isinstance(msg, Exception)
        )

    def safe(self, fn, background=False):
        try:
            fn()
        except Exception as ex:
            self.record(ex)
            if background:
                self.statusBar().showMessage("Ошибка — " + str(ex))
            else:
                box = QMessageBox(QMessageBox.Warning, "GGTorrent", "", parent=self)
                box.setTextFormat(Qt.PlainText)
                box.setText(tr(str(ex)))
                box.exec()

    def files(self):
        names, _ = QFileDialog.getOpenFileNames(
            self, "Добавить", self.e.c["dest"], "Торренты (*.torrent)"
        )
        if names:
            self.sources(names)

    def magnet(self):
        data, ok = QInputDialog.getMultiLineText(self, "Magnet", "По одной magnet-ссылке в строке")
        if ok:
            urls = [u.strip() for u in data.splitlines() if u.strip()]
            if any(not u.lower().startswith("magnet:?") for u in urls):
                raise ValueError("Ожидается magnet-ссылка")
            self.sources(urls)

    def dragEnterEvent(self, ev):
        if ev.mimeData().hasUrls() or ev.mimeData().text().lower().startswith("magnet:?"):
            ev.acceptProposedAction()

    def dropEvent(self, ev):
        m = ev.mimeData()
        urls = [
            u.toLocalFile() if u.isLocalFile() else u.toString(QUrl.FullyEncoded) for u in m.urls()
        ] or [m.text()]
        self.safe(lambda: self.sources(urls))
        ev.acceptProposedAction()

    def sources(self, urls, category=None, replay=False):
        if not urls:
            return
        if any(
            not (
                u.lower().startswith("magnet:?")
                or (Path(u).is_absolute() and not u.startswith(("\\\\", "//")))
            )
            for u in urls
        ):
            raise ValueError("Только локальные .torrent или magnet-ссылки")
        if len(urls) > 100:
            raise ValueError("За один раз можно добавить до 100 задач")
        group, name = self.sidebar.selected_key()
        initial = (
            name if group == "Категории" and self.e.c["sidebar"] else self.e.c["category_default"]
        )
        d = LocationDialog(self, self.e, len(urls), initial if category is None else category)
        if not d.exec():
            return
        opts = d.values()
        opts["category"] = mapping(self.e.c, opts["category"]) or opts["category"]
        dest = local_dir(opts.pop("dest"))
        scope = d.scope.currentData()
        remembered = False
        for source in urls:

            def add_one():
                nonlocal remembered
                p = parse(source)
                existing, previous = records.match(self.e.c, identity(p))
                if existing:
                    if existing in self.rows:
                        self.table.setCurrentItem(self.rows[existing])
                    job = self.e.jobs[existing]
                    name = job.get("alias") or (
                        self.rows[existing].text(1) if existing in self.rows else ""
                    )
                    library_views.duplicate(self, name, job.get("category", ""))
                    return
                if (
                    previous
                    and not replay
                    and not library_views.duplicate(
                        self, previous["name"], previous["category"], True
                    )
                ):
                    return
                p.save_path = str(dest)
                if p.ti:
                    dialog = Files(self, p.ti, dest)
                    if not dialog.exec():
                        return
                    p.file_priorities = dialog.priorities
                k = self.e.add(p, **opts)
                if not remembered:
                    save_path(self.e, opts["category"], dest, scope)
                    remembered = True
                self.tick()
                self.sidebar.setCurrentItem(self.sidebar.nodes["status", STATES[0]])
                self.search.clear()
                self.table.setCurrentItem(self.rows[k])

            self.safe(add_one)

    def count_removed(self, state):
        previous = self.e.c.get("include_removed", True)
        self.e.c["include_removed"] = state
        try:
            self.e.persist()
        except Exception:
            self.e.c["include_removed"] = previous
            self.stats.include_removed.setChecked(previous)
            raise
        self.tick()

    def restore_tasks(self):
        count = self.e.restore_tasks()
        self.e.persist()
        missing = len(self.e.jobs.keys() - self.e.handles.keys())
        self.tick()
        text = f"Восстановлено задач — {count}. Недоступно — {missing}."
        if missing:
            text += " Проверьте подключение диска и журнал."
        QMessageBox.information(self, "Восстановление", text)

    def locations(self, category=None):
        d = LocationDialog(self, self.e, category=category)
        if d.exec():
            self.tick()

    def open_sidebar(self, item):
        key = item.data(0, ROLE)
        if not key:
            return
        group, name = key
        if group == "Папки":
            open_folder(name)
        elif group == "Категории":
            if mapping(self.e.c, name):
                open_folder(destination(self.e.c, name))
            else:
                self.locations(name)

    def open_download(self):
        k = self.current()
        if k:
            return open_folder(folder_for_task(self.e.handles[k]))
        group, name = self.sidebar.selected_key()
        if group == "Папки":
            return open_folder(name)
        open_folder(destination(self.e.c, name if group == "Категории" else ""))

    def open_content(self):
        item = self.content.currentItem()
        k = self.current()
        if not k or not item or self.detail_key != k:
            return
        parts = []
        if not item.childCount():
            item = item.parent()
        while item:
            parts.append(item.text(0))
            item = item.parent()
        open_folder(content_folder(self.e.handles[k].status().save_path, reversed(parts)))

    def create(self):
        if self.maker and self.maker.isRunning():
            raise ValueError("Создание уже выполняется")
        kind, ok = QInputDialog.getItem(
            self, "Новая раздача", "Источник", ["Файл", "Папка"], 0, False
        )
        if not ok:
            return
        path = (
            QFileDialog.getOpenFileName(self, "Файл")[0]
            if kind == "Файл"
            else QFileDialog.getExistingDirectory(self, "Папка")
        )
        if not path:
            return
        url, ok = QInputDialog.getText(self, "Трекер", "URL трекера или пустая строка для DHT")
        if not ok:
            return
        if url and not valid_tracker(url):
            raise ValueError("Недопустимый трекер")
        out, _ = QFileDialog.getSaveFileName(
            self, "Сохранить новый файл", path + ".torrent", "Torrent (*.torrent)"
        )
        if out:
            self.maker = Maker(self)
            self.maker.src, self.maker.out, self.maker.tracker = Path(path), Path(out), url
            self.maker.result.connect(self.record)
            self.maker.result.connect(lambda s: QMessageBox.information(self, "Создание", s))
            self.record("Создание торрента началось")
            self.maker.start()

    def selected(self):
        return [r.data(0, ROLE) for r in self.table.selectedItems() if not r.isHidden()]

    def current(self):
        keys = self.selected()
        return keys[0] if len(keys) == 1 else None

    def copy(self):
        keys = self.selected()
        if keys:
            urls = [lt.make_magnet_uri(self.e.handles[k]) for k in keys]
            from urllib.parse import parse_qsl, urlencode

            QApplication.clipboard().setText(
                "\n".join(
                    "magnet:?"
                    + urlencode(
                        [(k, v) for k, v in parse_qsl(urlsplit(u).query) if k in ("xt", "dn")],
                        safe=":",
                    )
                    for u in urls
                )
            )
            self.record("Скопированы magnet-ссылки без адресов и ключей трекеров")

    def task(self, op, all_jobs=False):
        e = self.e
        keys = list(e.handles) if all_jobs else self.selected()
        if op == "open" and len(keys) <= 1:
            return self.open_download()
        if not keys:
            return
        if op in ("properties", "choose", "open", "move") and len(keys) != 1:
            raise ValueError("Выберите одну задачу")
        if op == "remove":
            dialog = removal.DeleteDialog(self, e, keys)
            if dialog.exec() != QDialog.Accepted:
                return
            failures = e.remove_many(keys, dialog.plan)
            self.tick()
            if failures:
                msg = QMessageBox(
                    QMessageBox.Warning,
                    "Удаление",
                    f"Задачи удалены из списка. Не удалось удалить файлов — {len(failures)}.",
                    parent=self,
                )
                msg.setDetailedText("\n".join(f"{path} — {reason}" for path, reason in failures))
                msg.exec()
            return
        if op in ("up", "down"):
            order = list(e.jobs)
            step = -1 if op == "up" else 1
            for k in order[:] if step < 0 else order[::-1]:
                i = order.index(k)
                if k in keys and 0 <= i + step < len(order) and order[i + step] not in keys:
                    order[i], order[i + step] = order[i + step], k
            e.c["jobs"] = e.jobs = {k: e.jobs[k] for k in order}
            self.table.sortItems(0, Qt.AscendingOrder)
        else:
            for k in keys:
                h, j = e.handles[k], e.jobs[k]
                if op in ("pause", "resume", "force_start", "halt"):
                    e.control(k, op, all_jobs)
                elif op == "announce":
                    h.force_reannounce()
                elif op == "check":
                    if h.torrent_file():
                        inspect_files(h.torrent_file(), h.status().save_path)
                    if j.get("moving"):
                        raise ValueError("Дождитесь завершения перемещения")
                    e.checks.request(k)
                elif op == "move":
                    path = QFileDialog.getExistingDirectory(
                        self, "Переместить в", destination(e.c, j["category"])
                    )
                    if path:
                        if not h.torrent_file():
                            raise ValueError("Дождитесь метаданных")
                        inspect_files(h.torrent_file(), path)
                        path = str(local_dir(path))
                        if j.get("moving"):
                            raise ValueError("Перенос уже начат. Проверьте журнал.")
                        if Path(h.status().save_path) == Path(path):
                            continue
                        j["moving"] = path
                        try:
                            e.persist()
                            h.move_storage(path, lt.move_flags_t.fail_if_exist)
                        except Exception:
                            j.pop("moving", None)
                            e.persist()
                            raise
                elif op == "properties":
                    d = Form(self, "Параметры задачи", j, JOB)
                    if d.exec():
                        j.update(d.values())
                        e.apply_job(k)
                elif op == "choose":
                    ti = h.torrent_file()
                    if not ti:
                        raise ValueError("Дождитесь получения метаданных")
                    d = Files(
                        self,
                        ti,
                        h.status().save_path,
                        None if j["review"] else h.get_file_priorities(),
                    )
                    if d.exec():
                        e.approve(k, d.priorities)
                e.save(k)
        e.persist()
        self.tick()

    def column(self, i, visible):
        self.table.setColumnHidden(i, not visible)
        self.e.c["hidden_columns"] = [
            j for j in range(1, self.table.columnCount()) if self.table.isColumnHidden(j)
        ]
        self.e.persist()

    def classify(self, attr):
        keys = self.selected()
        if not keys:
            return
        caption = "Категория" if attr == "category" else "Метки через запятую"
        if attr == "category":
            names = [""] + category_names(self.e)
            value, ok = QInputDialog.getItem(
                self,
                caption,
                "Изменится категория. Для переноса файлов используйте «Переместить данные».",
                names,
                names.index(self.e.jobs[keys[0]][attr]),
                True,
            )
        else:
            value, ok = QInputDialog.getText(
                self,
                caption,
                "Пустая строка очистит поле у выбранных задач",
                text=self.e.jobs[keys[0]][attr],
            )
        if ok:
            for k in keys:
                if k in self.e.jobs:
                    self.e.jobs[k][attr] = value.strip()
            self.e.persist()
            self.tick()

    def quiet(self):
        self.e.c["alt"] = self.actions["quiet"].isChecked()
        self.e.persist()
        self.tick()

    def apply_view(self):
        c = self.e.c
        self.sidebar.setVisible(c["sidebar"])
        self.ui.railPanel.setVisible(c["sidebar"])
        self.ui.resize()
        self.bar.setVisible(c["toolbar"])
        self.tabs.setVisible(c["details"])
        for t in (self.table, self.peers, self.content, self.trackers):
            t.setAlternatingRowColors(c["zebra"])
        self.log.setMaximumBlockCount(c["log_lines"])
        self.graph.set_minutes(c["history"])
        self.ui.tabNames[4] = tr("Скорость")
        self.ui.compact = None
        self.ui.size_tabs()

    def double_click(self):
        k = self.current()
        if not k:
            return
        j = self.e.jobs[k]
        op = ["choose", "open", "resume" if j["paused"] else "pause", "properties"][
            self.e.c["double"]
        ]
        self.task("choose" if j["review"] else op)

    def settings(self, speed_page=False, connection=False):
        page = "Соединение" if connection else "Скорость" if speed_page else "Общие"
        d = Preferences(self, self.e.c, self.apply_settings, initial=page)
        d.exec()
        d.deleteLater()

    def apply_settings(self, new):
        e = self.e
        restart_language = e.c["language"] != new["language"]
        e.configure(new)
        if restart_language:
            self.statusBar().showMessage(
                tr("Язык изменится после перезапуска.") + " / Restart GGTorrent", 12000
            )
        self.apply_view()
        self.tick()
        self.record("Настройки сохранены")

    def changed(self, *args):
        self.detail_key = None
        self.safe(self.details, True)

    def filter_rows(self, *args):
        mode = self.sidebar.selected_key() if self.e.c["sidebar"] else ("status", STATES[0])
        text = self.search.text().casefold()
        for k, r in self.rows.items():
            if k not in self.status:
                continue
            r.setHidden(
                mode not in self.sidebar.members.get(k, set())
                or text not in " ".join(r.text(i) for i in [1, 11, 12, 15]).casefold()
            )

        if hasattr(self, "ui"):
            self.ui.refresh()

    def tick(self):
        e = self.e
        if self.remote:
            r = self.remote
            if time.monotonic() >= r.expires or r.server_address[0] not in dict(interfaces()):
                r.stop()
                self.remote = None
                self.record("Доступ с телефона завершён")
            else:
                while not r.commands.empty():
                    k, op = r.commands.get_nowait()
                    if k in e.handles:
                        e.control(k, op)
                        e.persist()
                        e.save(k)
                        self.record("Телефон · " + ("пауза" if op == "pause" else "продолжить"))
        self.status = e.update()
        self.route_health.tick(e)
        self.task_icons.update(e, self.status)
        self.services.tick()
        if self.remote:
            self.remote.rows = {
                k: f"{e.jobs[k]['alias'] or s.name or 'Magnet'} · {state} · {progress_text(s, e.jobs[k]["review"])} · ↓ {rate(s.download_payload_rate)}"
                for k, (s, state) in self.status.items()
            }
        for k in set(self.rows) - set(self.status):
            r = self.rows.pop(k)
            self.table.takeTopLevelItem(self.table.indexOfTopLevelItem(r))
        down = up = 0
        self.table.setUpdatesEnabled(False)
        try:
            for n, (k, (s, state)) in enumerate(self.status.items(), 1):
                j = e.jobs[k]
                if k not in self.rows:
                    self.rows[k] = Row(self.table)
                    self.rows[k].setData(0, ROLE, k)

                r = self.rows[k]
                title = j["alias"] or s.name or "Magnet"
                artwork = self.task_icons.icons.get(k)
                if artwork:
                    if r.icon(1).cacheKey() != artwork.cacheKey():
                        r.setIcon(1, artwork)
                        self.artwork_changed.emit(k)
                elif r.text(1) != title or getattr(r, "has_artwork", False):
                    r.setIcon(1, skin.file_icon(title))
                    self.artwork_changed.emit(k)
                r.has_artwork = bool(artwork)
                down += s.download_payload_rate
                up += s.upload_payload_rate
                seeds = s.num_seeds
                peers = max(0, s.num_peers - seeds)
                known_s = max(s.list_seeds, s.num_complete, seeds)
                known_p = max(s.list_peers - s.list_seeds, s.num_incomplete, peers)
                ratio = s.all_time_upload / max(1, s.all_time_download)
                progress = 0 if j["review"] else s.progress
                display_state = (
                    tr(state) + " ⚡"
                    if j["force"]
                    and not j["paused"]
                    and state in ("Загрузка", "Раздача", "Готово", "Метаданные")
                    else tr(state)
                )
                values = [
                    n,
                    j["alias"] or s.name or "Magnet",
                    display_state,
                    f"{seeds} ({known_s})",
                    f"{peers} ({known_p})",
                    progress_text(s, j["review"]),
                    size(s.total_wanted),
                    rate(s.download_payload_rate),
                    rate(s.upload_payload_rate),
                    eta(s),
                    f"{ratio:.2f}" if s.all_time_download else "—",
                    j["category"],
                    j["tag"],
                    size(j["traffic"][0]),
                    size(j["traffic"][1]),
                    s.save_path,
                ]
                for i, v in enumerate(values):
                    r.setText(i, str(v))
                for i, v in [
                    (0, n),
                    (3, seeds),
                    (4, peers),
                    (5, progress),
                    (6, s.total_wanted),
                    (7, s.download_payload_rate),
                    (8, s.upload_payload_rate),
                    (10, ratio),
                    (13, j["traffic"][0]),
                    (14, j["traffic"][1]),
                ]:
                    r.setData(i, ROLE + 1, v)
            self.sidebar.refresh(e, self.status)
            self.filter_rows()
        finally:
            self.table.setUpdatesEnabled(True)
        self.seq += 1
        self.graph.sample(down, up)
        for (_, _, meter), speed_now in zip(self.ui.meters, (down, up)):
            meter.setText(rate(speed_now) if speed_now else "0 " + tr("Б") + tr("/с"))

        logged_errors = set(e.errors.values()).intersection(e.messages)
        for msg in e.messages:
            self.record(msg, failed=msg in logged_errors)
        e.messages.clear()
        for k in e.completed:
            if k in self.rows:
                name = self.rows[k].text(1)
                self.record("Завершено — " + name)
                if e.c["notify"]:
                    self.tray.showMessage("Загрузка завершена", name)
        e.completed.clear()
        errors = {
            k: e.errors.get(k) or s.errc.message()
            for k, (s, state) in self.status.items()
            if state == "Ошибка"
        }
        for k, msg in errors.items():
            if self.last_errors.get(k) != msg:
                description = self.rows[k].text(1) + " — " + msg
                if msg not in logged_errors:
                    self.record(description, failed=True)
                if e.c["error_notify"]:
                    self.tray.showMessage("Ошибка загрузки", description)
        self.last_errors = errors
        e.peaks = [max(e.peaks[0], down), max(e.peaks[1], up)]

        route = (e.effective_ip, e.path, e.c["direct"])
        now = time.monotonic()
        if getattr(self, "speed_route", None) != route or now - getattr(self, "speed_time", 0) > 10:
            self.speed_route = route
            self.speed_samples = []
            e.torrent_reference = 0
        if now - getattr(self, "speed_time", 0) >= 0.8:
            self.speed_time = now
            self.speed_samples = (self.speed_samples + [down / 125000])[-5:]
            if len(self.speed_samples) == 5:
                e.torrent_reference = max(e.torrent_reference, min(self.speed_samples))
        self.show_stats()
        current = f"↓ {rate(down)}    ↑ {rate(up)}"
        if current != self.tray_rates.text():
            self.tray_rates.setText(current)
            self.tray.setToolTip("GGTorrent\n" + current)
        if e.reconnecting:
            net = tr("Переподключение…")
        elif e.c["direct"]:
            net = e.path.adapter if e.online else tr("Нет прямого подключения")
        else:
            net = tr("Нет интерфейса" if not e.online else e.c["bind"] or "Все интерфейсы")
        if e.path.vpn:
            net += " · " + direct.vpn_text(e.path)
        rates = "" if e.c["sidebar"] else f"↓ {rate(down)}    ↑ {rate(up)}    •    "

        def limit(k):
            pct = e.c["pct_" + k]
            val = e.rates[k + "load_rate_limit"]
            if pct and not e.alt and not e.gov.active:
                return f"{pct}%"
            return (
                f"{val / 125000:.2f}".rstrip("0").rstrip(".") + " " + tr("Мбит/с") if val else "∞"
            )

        caption = tr("Тихий режим" if e.alt else "Лимиты")
        self.limit_button.setIcon(skin.icon("quiet" if e.alt else "speed", skin.INK["primary"]))
        speeds = lang.quantity("↓ " + limit("down") + "   ↑ " + limit("up"))
        if e.gov.active and e.c["share"] and not e.gov.hold:
            caption += " · " + tr("Авто" if e.gov.prev and e.gov.prev[0] else "Нет счётчиков")
        self.limit_button.setText(caption + "   " + speeds)
        if self.remote:
            rates = "Телефон включён · " + rates
        info = f"{rates}{tr('Задач')} {len(self.rows)}    •    {tr(net)}    •    {tr('Порт')} {e.session.listen_port()}"
        full = (
            info
            + f"    •    {tr('Очередь записи')} {size(e.ctrl.window)}    •    "
            + tr("Тихий режим" if e.alt else "Обычные лимиты")
        )
        self._status_parts = (info, full)
        self.fit_status()
        self.details()

    def fit_status(self):
        info, full = self._status_parts
        bar = self.statusBar()
        bar.setToolTip(full)
        self.game_badge.refresh()
        extra = self.route_button.refresh()
        space = max(
            0,
            self.width()
            - extra
            - self.game_badge.sizeHint().width()
            - self.limit_button.sizeHint().width()
            - 65,
        )
        bar.showMessage(
            "   "
            + bar.fontMetrics().elidedText(
                full if bar.fontMetrics().horizontalAdvance(full) <= space else info,
                Qt.ElideRight,
                space,
            )
        )

    def show_stats(self):
        e = self.e
        if self.tabs.currentWidget() == self.stats:
            self.stats.refresh(
                self,
                "\n".join(
                    [
                        tr("Время работы")
                        + f"   {int(time.monotonic() - self.started) // 60} {tr('мин')}",
                        tr("За сеанс") + f"   ↓ {size(e.traffic[0])}    ↑ {size(e.traffic[1])}",
                        tr("Пиковая скорость") + f"   ↓ {rate(e.peaks[0])}    ↑ {rate(e.peaks[1])}",
                        tr("Средняя за сеанс")
                        + f"   ↓ {rate(e.traffic[0] / max(1, time.monotonic() - self.started))}    ↑ {rate(e.traffic[1] / max(1, time.monotonic() - self.started))}",
                        tr("Прочий трафик ПК (оценка)")
                        + f"   ↓ {rate(e.gov.external[0])}    ↑ {rate(e.gov.external[1])}"
                        if e.c["share"]
                        else tr("Учёт стороннего трафика выключен"),
                        f"{tr(e.gov.note)} · {tr('Множитель')} {e.gov.scale:.0%} · {tr('Базовая задержка')} {e.gov.baseline} {tr('мс')}"
                        if e.gov.baseline is not None
                        else tr(e.gov.note),
                        tr("Простой до смены задачи") + f"   {e.c['stall_seconds']} {tr('с')}"
                        if e.c["stall_seconds"]
                        else tr("Обычная очередь"),
                        tr("Подключения к сидам")
                        + f"   {sum(s.num_seeds for s, _ in self.status.values())}",
                        tr("Прочие подключения")
                        + f"   {sum(max(0, s.num_peers - s.num_seeds) for s, _ in self.status.values())}",
                        tr("Ошибки хеширования")
                        + f"   {size(sum(s.total_failed_bytes for s, _ in self.status.values()))}",
                        tr("Повторные данные")
                        + f"   {size(sum(s.total_redundant_bytes for s, _ in self.status.values()))}",
                        tr("Потоки проверки")
                        + f"   {e.c['hash_threads']}    •    {tr('Очередь записи')}   {size(e.ctrl.window)}",
                    ]
                ),
            )

    def details(self):
        k = self.current()
        tab = self.tabs.currentIndex()
        if k not in self.status or k not in self.e.handles:
            self.summary.setPlainText(
                "Выберите задачу. Для magnet после получения метаданных дважды нажмите на строку."
            )
            for t in (self.peers, self.trackers, self.content):
                t.clear()
            self.detail_key = None
            return
        s, state = self.status[k]
        h = self.e.handles[k]
        j = self.e.jobs[k]
        if tab == 0:
            hs = h.info_hashes()
            hashes = " ".join(str(x) for x in (hs.v1, hs.v2) if not x.is_all_zeros())
            text = "\n".join(
                [
                    "Задача\t"
                    + s.name
                    + "   •   "
                    + state
                    + "   "
                    + (self.e.errors.get(k) or (s.errc.message() if s.errc.value() else "")),
                    "Папка\t" + s.save_path,
                    "Хеш\t" + hashes,
                    progress_text(s) if s.state in (
                        lt.torrent_status.checking_files, lt.torrent_status.checking_resume_data
                    ) else f"Загружено\t{size(s.total_wanted_done)} из {size(s.total_wanted)}    •    Осталось {size(max(0, s.total_wanted - s.total_wanted_done))}    •    Ошибки хеша {size(s.total_failed_bytes)}",
                    f"Подключения\tСиды {s.num_seeds}    •    Пиры {max(0, s.num_peers - s.num_seeds)}    •    Известные адреса {s.list_peers}",
                    f"Параметры\tПотоки проверки {self.e.c['hash_threads']}    •    libtorrent {lt.version}    •    DHT {'вкл' if s.announcing_to_dht else 'нет'}    •    Последовательно {'да' if j['seq'] else 'нет'}",
                    "Дважды нажмите на задачу для выбора файлов." if j["review"] else "",
                ]
            ).rstrip()
            if self.summary.toPlainText() != text:
                scroll = self.summary.verticalScrollBar()
                offset = scroll.value() if getattr(self, "summary_key", None) == k else 0
                self.summary_key = k
                self.summary.setPlainText(text)
                scroll.setValue(offset)
        elif tab == 1:
            if self.detail_key != k:
                self.content.clear()
                if not s.has_metadata:
                    return
                self.content.blockSignals(True)
                try:
                    self.filetree = FileTree(
                        self.content,
                        inspect_files(h.torrent_file(), s.save_path),
                        h.get_file_priorities(),
                    )
                finally:
                    self.content.blockSignals(False)
                self.content_dirty = False
                self.apply_files.setEnabled(False)
                self.detail_key = k
            self.content.blockSignals(True)
            try:
                self.filetree.update(
                    h.file_progress(), h.get_file_priorities(), not self.content_dirty
                )
            finally:
                self.content.blockSignals(False)
        elif tab == 2:
            self.peers.clear()
            for p in h.get_peer_info():
                host, port = p.ip
                if self.e.c["mask"]:
                    host = "•••"
                QTreeWidgetItem(
                    self.peers,
                    [
                        f"{host}:{port}",
                        "Сид" if p.flags & lt.peer_info.seed else "Пир",
                        p.client.decode("utf8", "replace")
                        if isinstance(p.client, bytes)
                        else str(p.client),
                        f"{p.progress:.1%}",
                        rate(p.payload_down_speed),
                        rate(p.payload_up_speed),
                        str(p.rtt),
                        str(p.num_hashfails),
                    ],
                )
        elif tab == 3:
            chosen = {r.data(0, ROLE) for r in self.trackers.selectedItems()}
            self.trackers.clear()
            for t in h.trackers():
                u = urlsplit(t["url"])
                label = f"{u.scheme}://{u.netloc}"
                stats = [
                    v
                    for ep in t.get("endpoints", [])
                    for v in ep.get("info_hashes", [])
                    if isinstance(v, dict)
                ]

                def count(field):
                    n = max(
                        [int(v.get(field, -1)) for v in stats]
                        + [int(t.get(field, -1)) if t.get("verified") else -1]
                    )
                    return str(n) if n >= 0 else "—"

                r = QTreeWidgetItem(
                    self.trackers,
                    [
                        label,
                        str(t["tier"]),
                        "Да" if t.get("verified") else "Нет",
                        count("scrape_complete"),
                        count("scrape_incomplete"),
                    ],
                )
                r.setData(0, ROLE, t["url"])
                r.setSelected(t["url"] in chosen)

    def mark_content(self, item, column):
        if column == 0:
            self.content_dirty = True
            self.apply_files.setEnabled(True)

    def apply_content(self):
        k = self.current()
        if not k or self.detail_key != k:
            return
        h = self.e.handles[k]
        base = h.get_file_priorities()
        p = self.filetree.checked(base, len(base))
        rows = inspect_files(h.torrent_file(), h.status().save_path)
        if any(
            p[i] and not base[i] and (Path(h.status().save_path) / name).exists()
            for i, name, _ in rows
        ):
            if (
                QMessageBox.question(
                    self,
                    "Проверка",
                    "Существующие файлы могут быть перезаписаны. Продолжить?",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No,
                )
                != QMessageBox.Yes
            ):
                return
        self.e.approve(k, p)
        self.content_dirty = False
        self.apply_files.setEnabled(False)

    def detail_action(self, op):
        k = self.current()
        if not k:
            return
        h = self.e.handles[k]
        if isinstance(op, int):
            if self.e.jobs[k]["review"]:
                self.task("choose")
                return
            p = h.get_file_priorities()
            if self.content_dirty:
                raise ValueError("Сначала примените выбор файлов.")
            for i in self.filetree.selected():
                p[i] = op
            if not any(p[i] for i in self.filetree.leaves):
                raise ValueError("Оставьте хотя бы один файл")
            self.e.set_priorities(k, p)
        elif op == "refresh":
            h.force_reannounce()
            h.scrape_tracker()
        else:
            if not h.torrent_file() or h.torrent_file().priv():
                raise ValueError(
                    "Дождитесь метаданных. Для частных раздач редактирование отключено."
                )
            if op == "add":
                url, ok = QInputDialog.getText(self, "Добавить трекер", "HTTP, HTTPS или UDP")
                if not ok:
                    return
                if not valid_tracker(url):
                    raise ValueError("Недопустимый URL")
                h.add_tracker({"url": url, "tier": len(h.trackers())})
            else:
                urls = {r.data(0, ROLE) for r in self.trackers.selectedItems()}
                h.replace_trackers(
                    [
                        {"url": t["url"], "tier": t["tier"]}
                        for t in h.trackers()
                        if t["url"] not in urls
                    ]
                )
        self.e.save(k)
        self.details()

    def changeEvent(self, event):
        super().changeEvent(event)
        if (
            event.type() == QEvent.WindowStateChange
            and self.isMinimized()
            and self.e.c["min_tray"]
            and self.tray.isSystemTrayAvailable()
        ):
            self.hide()

    def tray_activated(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.restore()

    def restore(self):
        if self.isMaximized():
            self.showMaximized()
        else:
            self.showNormal()
        self.raise_()
        self.activateWindow()

    def quit(self):
        self.quitting = True
        self.close()

    def closeEvent(self, event):
        if not self.quitting and self.e.c["tray"] and self.tray.isSystemTrayAvailable():
            self.hide()
            event.ignore()
            return
        if self.maker and self.maker.isRunning():
            self.quitting = False
            QMessageBox.information(self, "GGTorrent", "Дождитесь создания торрента.")
            event.ignore()
            return
        if self.e.c["confirm_exit"] and any(not s.paused for s, _ in self.status.values()):
            if (
                QMessageBox.question(self, "GGTorrent", "Есть активные задачи. Завершить работу?")
                != QMessageBox.Yes
            ):
                self.quitting = False
                event.ignore()
                return
        self.timer.stop()
        if self.remote:
            self.remote.stop()
            self.remote = None
        self.tray.hide()
        try:
            self.e.shutdown()
        except Exception as ex:
            if (
                QMessageBox.question(
                    self,
                    "Ошибка сохранения",
                    str(ex) + "\nВыйти с риском потери последних изменений?",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No,
                )
                != QMessageBox.Yes
            ):
                self.quitting = False
                self.timer.start()
                self.tray.show()
                self.restore()
                event.ignore()
                return
        else:
            if self.services.on_exit and self.services.ready:
                try:
                    updater.install(self.services.ready)
                except Exception as ex:
                    QMessageBox.warning(self, "Обновление", str(ex))
        event.accept()
        self.route_health.stop()
        self.task_icons.close()
        self.exited.emit()
