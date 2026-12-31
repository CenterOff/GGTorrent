from PySide6.QtCore import Qt, QTimer
from presentation import route_ui
from PySide6.QtWidgets import (
    QDialog,
    QWidget,
    QLabel,
    QLineEdit,
    QComboBox,
    QSpinBox,
    QDoubleSpinBox,
    QCheckBox,
    QPushButton,
    QFormLayout,
    QVBoxLayout,
    QHBoxLayout,
    QStackedWidget,
    QListWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QFileDialog,
    QMessageBox,
    QScrollArea,
    QAbstractItemView,
)
from core import interfaces
from locations import category_names, create_dialog, open_folder, safe, LocationDialog
import skin
from bandwidth import Limits, GAME_FIELDS
from options import PAGES, FIELDS
from urllib.parse import urlsplit
from collections import Counter
import time, re

from lang import tr


class Preferences(QDialog):
    def __init__(self, parent, c, apply, *, initial=None):
        super().__init__(parent)
        self.setWindowTitle("Настройки GGTorrent")
        self.resize(830, 590)
        self.setMinimumSize(705, 470)
        self.apply = apply
        self.fields = {}
        layout = QVBoxLayout(self)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Найти настройку по названию")
        self.search.setClearButtonEnabled(True)
        layout.addWidget(self.search)
        body = QHBoxLayout()
        layout.addLayout(body, 1)
        self.nav = QListWidget()
        self.nav.setFixedWidth(185)
        self.stack = QStackedWidget()
        body.addWidget(self.nav)
        body.addWidget(self.stack, 1)
        self.initial_values = {k: c[k] for k in FIELDS}
        self.forms = [None] * len(PAGES)
        titles = [title for title, _, _ in PAGES]
        self.connection_index = titles.index("Соединение")
        self.speed_index = titles.index("Скорость")
        for title in titles:
            self.nav.addItem(tr(title))
            self.stack.addWidget(QWidget())

        start = titles.index(initial) if initial else 0
        self.nav.currentRowChanged.connect(self.open_page)
        self.search.textChanged.connect(self.find)
        if initial is None:
            for index in range(len(PAGES)):
                self.build_page(index)
        foot = QHBoxLayout()
        layout.addLayout(foot)
        for label, fn in [
            ("Сбросить раздел", self.reset),
            ("Применить", self.commit),
            ("ОК", self.accept),
            ("Отмена", self.reject),
        ]:
            btn = QPushButton(label)
            btn.setAutoDefault(False)
            btn.clicked.connect(fn)
            foot.addWidget(btn)
            if label == "Сбросить раздел":
                foot.addStretch()
        skin.prefs(self)
        self.nav.setCurrentRow(start)

    def open_page(self, index):
        if index < 0:
            return
        self.build_page(index)
        self.stack.setCurrentIndex(index)
        self.filter_page(index, self.search.text().strip().casefold())

    def build_page(self, index):
        if self.forms[index] is not None:
            return
        title, desc, rows = PAGES[index]
        c = self.initial_values
        placeholder = self.stack.widget(index)
        self.stack.removeWidget(placeholder)
        placeholder.deleteLater()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        page = QWidget()
        scroll.setWidget(page)
        self.stack.insertWidget(index, scroll)
        v = QVBoxLayout(page)
        heading = QLabel(title)
        font = heading.font()
        font.setBold(True)
        font.setPointSize(13)
        heading.setFont(font)
        v.addWidget(heading)
        info = QLabel(tr(desc))
        info.setWordWrap(True)
        v.addWidget(info)
        tips = {
            "Скорость": "Игровой режим проверяет шлюз, 1.1.1.1 и 8.8.8.8 каждые 2 с. Это не пинг сервера игры. Приоритет игры оставляет торрентам до 65% бюджета. Автопрофиль действует до закрытия игры.",
            "Общие": "Язык изменится при следующем запуске. История доступна по Ctrl+H.",
            "Очередь": "Если скорость не превышает порог заданное время, задача уступает место следующей. При 0 с очередь работает как обычно.",
            "Диск": "На разных физических дисках файлы проверяются параллельно. На одном диске или при неизвестном расположении — по очереди.",
        }
        if title == "Скорость":
            info.hide()
        elif title in tips:
            tip = skin.label(tr(tips[title]), "insight")
            tip.setWordWrap(True)
            v.addWidget(tip)
        if title == "Соединение":
            self.route_card = route_ui.RouteCard()
            self.route_note = self.route_card.info
            self.verdict = self.route_card.verdict
            v.addWidget(self.route_card)
            self.connection_index = index
        if title != "Скорость":
            v.addSpacing(10)
        form = QFormLayout()
        form.setVerticalSpacing(10)
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        v.addLayout(form)
        self.forms[index] = form
        for k, name, default, *bounds in rows:
            if k == "bind":
                w = QComboBox()
                w.addItem(tr("Все интерфейсы"), "")
                for ip, n in interfaces():
                    w.addItem(n + " · " + ip, ip)
                if w.findData(c[k]) < 0:
                    w.addItem(tr("Недоступен ·") + " " + c[k], c[k])
                w.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
                w.setMinimumContentsLength(18)
            elif len(bounds) == 1:
                w = QComboBox()
                for i, text in enumerate(bounds[0]):
                    w.addItem(text if k == "language" else tr(text), i)
            elif k in ("direct", "verify_route"):
                w = route_ui.RouteSwitch(tr(name))
            elif isinstance(default, bool):
                w = QCheckBox(tr(name))
            elif bounds:
                w = QDoubleSpinBox() if isinstance(default, float) else QSpinBox()
                w.setRange(*bounds)
                w.setMaximumWidth(150)
                w.setKeyboardTracking(False)
            else:
                w = QLineEdit()
            w.setAccessibleName(tr(name))
            self.fields[k] = w
            self.write(k, c[k])
            if title == "Скорость":
                continue
            if isinstance(w, QCheckBox):
                form.addRow(w)
            elif k == "dest":
                line = QHBoxLayout()
                line.addWidget(w)
                browse = QPushButton("Обзор…")
                browse.clicked.connect(self.browse)
                line.addWidget(browse)
                form.addRow(name, line)
                controls = QHBoxLayout()
                for text, fn in [
                    ("Создать папку…", self.create_folder),
                    ("Открыть", self.open_folder),
                    ("Папки категорий…", self.manage_folders),
                ]:
                    b = QPushButton(text)
                    b.setAutoDefault(False)
                    b.clicked.connect(fn)
                    controls.addWidget(b)
                v.addLayout(controls)
            else:
                label = QLabel(tr(name))
                label.setBuddy(w)
                label.setWordWrap(label.fontMetrics().horizontalAdvance(label.text()) > 355)
                form.addRow(label, w)
        if title == "Скорость":
            self.speed_index = index
            self.limits = Limits(self, v, desc, tips[title])
        v.addStretch()
        skin.prefs_page(page)
        if index == self.connection_index:
            self.fields["direct"].toggled.connect(self.show_route)
            self.fields["verify_route"].toggled.connect(self.show_route)
            self.route_timer = QTimer(self)
            self.route_timer.timeout.connect(self.show_route)
            self.route_timer.start(750)
            self.finished.connect(self.route_timer.stop)
            self.show_route()
        if title == "Диск":
            self.fields["adaptive"].toggled.connect(self.depend)
        if title == "Очередь":
            self.fields["stall_seconds"].valueChanged.connect(self.depend)
        if title == "Планировщик":
            self.fields["week"].currentIndexChanged.connect(self.depend)
        self.depend()

    def show_route(self, *args):
        route_ui.show_route(self)

    def depend(self, *args):
        if "slow_kib" in self.fields:
            self.fields["slow_kib"].setEnabled(bool(self.fields["stall_seconds"].value()))
        if "write_mb" in self.fields:
            self.fields["write_mb"].setEnabled(not self.fields["adaptive"].isChecked())
        if "week" not in self.fields:
            return
        for i in range(7):
            self.fields[f"day{i}"].setEnabled(self.fields["week"].currentData() == 3)

    def write(self, k, v):
        w = self.fields[k]
        if isinstance(w, QComboBox):
            w.setCurrentIndex(w.findData(v))
        elif isinstance(w, QCheckBox):
            w.setChecked(v)
        elif isinstance(w, QLineEdit):
            w.setText(v)
        else:
            w.setValue(v)

    def create_folder(self):
        safe(
            self,
            lambda: create_dialog(
                self, self.fields["dest"], self.fields["category_default"].text().strip()
            ),
        )

    def open_folder(self):
        safe(self, lambda: open_folder(self.fields["dest"].text().strip()))

    def manage_folders(self):
        e = self.parent().e
        previous = e.c["dest"]
        if LocationDialog(self, e, category=self.fields["category_default"].text().strip()).exec():
            if e.c["dest"] != previous:
                self.fields["dest"].setText(e.c["dest"])
            self.parent().tick()

    def browse(self):
        w = self.fields["dest"]
        folder = QFileDialog.getExistingDirectory(self, "Выберите папку", w.text())
        if folder:
            w.setText(folder)

    def matches(self, index, q):
        name, _, rows = PAGES[index]
        group = name + " " + tr(name)
        if index == self.speed_index:
            group += " Замер " + tr("Замер")
        return [q in (group + " " + f[1] + " " + tr(f[1])).casefold() for f in rows]

    def filter_page(self, index, q):
        visible = self.matches(index, q)
        if index == self.speed_index:
            if q and any(visible):
                key = PAGES[index][2][visible.index(True)][0]
                self.limits.section(0 if all(visible) else 1 if key in GAME_FIELDS else 2)
        else:
            for n, show in enumerate(visible):
                self.forms[index].setRowVisible(n, show)

    def find(self, text):
        q = text.strip().casefold()
        matches = [i for i in range(len(PAGES)) if any(self.matches(i, q))]
        for i in range(len(PAGES)):
            self.nav.item(i).setHidden(i not in matches)
        self.stack.setVisible(bool(matches))
        if matches:
            if self.nav.currentRow() not in matches:
                self.nav.setCurrentRow(matches[0])
            else:
                self.filter_page(self.nav.currentRow(), q)

    def reset(self):
        i = self.nav.currentRow()
        self.search.clear()
        if i == self.speed_index:
            self.limits.reset()
        for k, _, default, *_ in PAGES[i][2]:
            self.write(k, default)

    def values(self):
        return self.initial_values | {
            k: w.currentData()
            if isinstance(w, QComboBox)
            else w.isChecked()
            if isinstance(w, QCheckBox)
            else w.text().strip()
            if isinstance(w, QLineEdit)
            else w.value()
            for k, w in self.fields.items()
        }

    def commit(self):
        try:
            if self.forms[self.speed_index] is not None and self.limits.busy:
                raise ValueError("Дождитесь окончания замера или отмените его.")
            self.apply(self.values())
            return True
        except Exception as ex:
            QMessageBox.warning(self, "Настройки", str(ex))
            return False

    def accept(self):
        if self.commit():
            super().accept()


STATES = [
    "Все торренты",
    "Загружаются",
    "Раздаются",
    "Завершённые",
    "Активные",
    "Неактивные",
    "Приостановленные",
    "В очереди",
    "Без сидов",
    "Недавние",
    "Метаданные",
    "Выбор файлов",
    "Проверка",
    "Ошибки",
    "Мало места",
    "Нет интерфейса",
]
GROUPS = ["Категории", "Метки", "Трекеры", "Папки"]
ROLE = Qt.UserRole


class Sidebar(QTreeWidget):
    def __init__(self):
        super().__init__()
        self.setHeaderHidden(True)
        self.setIndentation(15)
        self.setMinimumWidth(170)
        self.setUniformRowHeights(True)
        self.setExpandsOnDoubleClick(True)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.nodes = {}
        self.groups = {}
        self.members = {}
        for name in STATES:
            self.node(self, ("status", name), name)
        for group in GROUPS:
            item = QTreeWidgetItem(self, [tr(group)])
            item.setFlags(item.flags() & ~Qt.ItemIsSelectable)
            font = item.font(0)
            font.setBold(True)
            item.setFont(0, font)
            self.groups[group] = item
            item.setExpanded(group in GROUPS[:2])
        self.setCurrentItem(self.nodes["status", STATES[0]])

    def node(self, parent, key, name):
        if (
            key[0] == "status"
            or not key[1]
            or (key[0] == "Категории" and name in ("Игры", "Приложения", "Фильмы", "Сериалы"))
        ):
            name = tr(name)
        item = QTreeWidgetItem(parent, [name])
        item.setData(0, ROLE, key)
        item.setData(0, ROLE + 6, name)
        self.nodes[key] = item

    def selected_key(self):
        item = self.currentItem()
        return (item.data(0, ROLE) if item else None) or ("status", STATES[0])

    def refresh(self, e, status):
        counts = Counter({("Категории", name): 0 for name in category_names(e)})
        self.members = {}
        now = time.time()
        for k, (s, state) in status.items():
            j = e.jobs[k]
            active = bool(s.download_payload_rate or s.upload_payload_rate)
            states = {STATES[0], "Активные" if active else "Неактивные"}
            if s.is_finished and s.has_metadata and not j["review"]:
                states.add("Завершённые")
            if state == "Загрузка" and not s.num_seeds:
                states.add("Без сидов")
            if s.added_time and now - s.added_time < e.c["recent_hours"] * 3600:
                states.add("Недавние")
            if state == "Остановлено":
                states.add("Приостановленные")
            states.add(
                {
                    "Пауза": "Приостановленные",
                    "Загрузка": "Загружаются",
                    "Ошибка": "Ошибки",
                    "Готово": "Раздаются",
                    "Раздача": "Раздаются",
                }.get(state, state)
            )
            keys = {("status", v) for v in states}
            keys.add(("Категории", j["category"].strip()))
            keys.add(("Папки", s.save_path))
            tags = {v.strip() for v in re.split("[,;]", j["tag"]) if v.strip()}
            keys.update(("Метки", v) for v in tags or {""})
            hosts = {urlsplit(t["url"]).hostname for t in e.handles[k].trackers()}
            keys.update(("Трекеры", v or "") for v in hosts or {""})
            self.members[k] = keys
            counts.update(keys)
        self.blockSignals(True)
        try:
            for key in list(self.nodes):
                if key[0] != "status" and key not in counts:
                    item = self.nodes.pop(key)
                    if self.currentItem() == item:
                        self.setCurrentItem(self.nodes["status", STATES[0]])
                    item.parent().removeChild(item)
            for key in sorted(counts):
                if key[0] != "status" and key not in self.nodes:
                    self.node(
                        self.groups[key[0]],
                        key,
                        key[1]
                        or {
                            "Категории": "Без категории",
                            "Метки": "Без меток",
                            "Трекеры": "Без трекера",
                        }.get(key[0], "—"),
                    )
            for key, item in self.nodes.items():
                item.setText(0, f"{item.data(0, ROLE + 6)}  ({counts[key]})")
        finally:
            self.blockSignals(False)
