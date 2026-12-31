from pathlib import Path
import threading, queue, time
from PySide6.QtCore import Qt, QTimer, QDateTime
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QCheckBox,
    QComboBox,
    QLabel,
    QFileDialog,
    QMessageBox,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QLineEdit,
    QProgressBar,
    QAbstractItemView,
)
from core import lt, read_task, inspect_files, local_dir, MiB
from activity import fmt, speed
from persistence import records, storage_jobs
import skin
from presentation import channel_ui
from PySide6.QtWidgets import QHeaderView, QSizePolicy, QWidget
from PySide6.QtCore import QRectF, QSize
from PySide6.QtGui import QPainter, QColor
from activity import directions, text
from lang import tr, decimal, quantity


def heading(layout, title, key):
    line = QHBoxLayout()
    symbol = QLabel()
    symbol.setPixmap(skin.icon(key, skin.INK["primary"]).pixmap(28, 28))
    line.addWidget(symbol)
    label = skin.label(tr(title), "sectionTitle")
    label.setWordWrap(True)
    line.addWidget(label, 1)
    layout.addLayout(line)


def button(row, title, fn, icon=None):
    btn = QPushButton(tr(title))
    if icon:
        btn.setProperty("accent", True)
        btn.setIcon(skin.icon(icon, "#ffffff"))
    btn.setAutoDefault(False)
    btn.clicked.connect(fn)
    row.addWidget(btn)
    return btn


class View(QDialog):
    def __init__(self, w, title, headers, key):
        super().__init__(w)
        self.w = w
        self.e = w.e
        self.resize(834, 546)
        self.setWindowTitle(tr(title))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(12)
        heading(layout, title, key)
        self.top = QHBoxLayout()
        layout.addLayout(self.top)
        self.note = QLabel()
        self.note.setObjectName("sub")
        self.note.setTextFormat(Qt.PlainText)
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        self.table = QTreeWidget()
        self.table.setAccessibleName(tr(title))
        self.table.setObjectName("ledger")
        self.table.setRootIsDecorated(False)
        self.table.setUniformRowHeights(True)
        self.table.setIconSize(QSize(18, 18))
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setHeaderLabels([tr(h) for h in headers])
        self.table.header().setStretchLastSection(False)
        self.table.header().setMinimumSectionSize(82)
        self.table.header().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.header().setSectionResizeMode(0, QHeaderView.Stretch)
        layout.addWidget(self.table, 1)
        self.empty = skin.label(tr("Нет данных"), "muted")
        self.empty.setAlignment(Qt.AlignCenter)
        self.empty.hide()
        layout.addWidget(self.empty, 1)
        self.bottom = QHBoxLayout()
        layout.addLayout(self.bottom)
        button(self.bottom, "Закрыть", self.reject)
        self.bottom.addStretch()

    def show_results(self):
        empty = self.table.topLevelItemCount() == 0
        self.table.setVisible(not empty)
        self.empty.setVisible(empty)


class History(View):
    def __init__(self, w):
        super().__init__(
            w,
            "История загрузок",
            ["Название", "Категория", "Скачано", "Отдано", "Состояние", "Дата удаления"],
            "past",
        )
        self.search = QLineEdit()
        skin.searchBox(self.search)
        self.search.setClearButtonEnabled(True)
        self.search.setPlaceholderText(tr("Поиск по названию или категории"))
        self.search.setAccessibleName(self.search.placeholderText())
        self.top.addWidget(self.search, 1)
        self.filter = QComboBox()
        self.filter.setAccessibleName(tr("Состояние"))
        self.filter.addItems([tr(s) for s in ("Все", "В списке", "Удалённые")])
        self.filter.currentIndexChanged.connect(self.refresh)
        self.top.addWidget(self.filter)
        self.keep = QCheckBox(tr("Сохранять историю"))
        self.keep.setChecked(self.e.c["remember_history"])
        self.keep.clicked.connect(
            lambda value: w.safe(lambda: self.e.configure({"remember_history": value}))
        )
        self.top.addWidget(self.keep)
        self.note.setText(
            tr(
                "До 500 удалённых задач. Хранятся названия, категории и хеши без путей и ключей трекеров."
            )
        )
        self.notice = self.note.text()
        self.clear_button = button(self.bottom, "Очистить историю", lambda: w.safe(self.clear))
        self.replay = button(self.bottom, "Скачать снова", lambda: w.safe(self.again), "down")
        self.table.itemSelectionChanged.connect(self.selection)
        self.search.textChanged.connect(self.refresh)
        self.table.itemActivated.connect(lambda *_: self.replay.click())
        w.artwork_changed.connect(self.update_icon)
        self.refresh()

    def selection(self):
        row = self.table.currentItem()
        entry = row.data(0, Qt.UserRole) if row and row.isSelected() else None
        self.replay.setEnabled(bool(entry))
        self.note.setText(
            tr("Для частной раздачи нужен исходный файл .torrent")
            if entry and entry["private"]
            else self.notice
        )

    def update_icon(self, key):
        if key in self.w.rows and key in self.live_rows:
            self.live_rows[key].setIcon(0, self.w.rows[key].icon(1))

    def refresh(self):
        self.live_rows = {}
        self.table.clear()
        mode = self.filter.currentIndex()
        q = self.search.text().casefold()
        for k, h in self.e.handles.items():
            j = self.e.jobs[k]
            name = j["alias"] or h.status().name or "Magnet"
            if mode != 2 and q in (name + " " + j["category"]).casefold():
                row = QTreeWidgetItem(
                    self.table,
                    [
                        name,
                        j["category"] or "—",
                        *map(fmt, j.get("traffic", [0, 0])),
                        tr("В списке"),
                        "—",
                    ],
                )
                self.live_rows[k] = row
                row.setIcon(0, self.w.task_icons.icons.get(k) or skin.file_icon(name))
                row.setToolTip(0, name)
        for item in self.e.c.get("recent_tasks", []):
            if mode == 1 or q not in (item["name"] + " " + item["category"]).casefold():
                continue
            row = QTreeWidgetItem(
                self.table,
                [
                    item["name"],
                    item["category"] or "—",
                    *map(fmt, item["traffic"]),
                    tr("Удалена"),
                    QDateTime.fromSecsSinceEpoch(item["time"]).toString("yyyy-MM-dd HH:mm"),
                ],
            )
            row.setData(0, Qt.UserRole, item)
            row.setIcon(0, skin.file_icon(item["name"]))
            row.setToolTip(0, item["name"])
        self.clear_button.setEnabled(bool(self.e.c.get("recent_tasks")))
        self.selection()
        self.show_results()

    def again(self):
        row = self.table.currentItem()
        if not row:
            return
        item = row.data(0, Qt.UserRole)
        if not item:
            raise ValueError(tr("Задача уже в списке"))
        if item["private"]:
            path, _ = QFileDialog.getOpenFileName(self, tr("Исходный торрент"), "", "*.torrent")
            if not path:
                return
            from core import parse, identity

            if not set(identity(parse(path))).intersection(item["hashes"]):
                raise ValueError(tr("Другая раздача"))
        else:
            path = records.magnet(item)
        self.accept()
        self.w.sources([path], item["category"], replay=True)

    def clear(self):
        if (
            QMessageBox.question(
                self,
                tr("История"),
                tr("Удалить историю? Счётчики трафика сохранятся."),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            != QMessageBox.Yes
        ):
            return
        self.e.c["recent_tasks"] = []
        self.e.persist()
        from persistence import recovery

        recovery.atomic(self.e.db.with_suffix(".bak"), self.e.db.read_bytes())
        self.refresh()


class Comparison(QWidget):
    def __init__(self, view):
        super().__init__(view)
        self.view = view
        self.setMinimumHeight(155)
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.bands = []
        self.setAccessibleName(tr("Статистика трафика"))

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            for rect, index in self.bands:
                if rect.contains(event.position()):
                    self.view.table.setCurrentItem(self.view.table.topLevelItem(index))
                    return

    def mouseMoveEvent(self, event):
        for rect, index in self.bands:
            if rect.contains(event.position()):
                self.setToolTip(self.view.caption(index))
                break
        else:
            self.setToolTip("")

    def paintEvent(self, event):
        v = self.view
        if not v.rows:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        idx = max(0, v.table.indexOfTopLevelItem(v.table.currentItem()))
        n = min(len(v.rows), 14, max(1, self.width() // 62))
        start = max(0, min(idx - n // 2, len(v.rows) - n))
        order = list(range(start, start + n))
        if v.mode.currentIndex() != 2:
            order.reverse()
        elif self.isRightToLeft():
            order.reverse()
        left, top = 92, 45
        width = (self.width() - left - 8) / n
        bottom = self.height() - 26
        peak = v.measure.currentIndex()
        offset = 2 * peak
        scale = max([1] + [max(v.rows[i][1][offset : offset + 2]) for i in order])
        format_value = speed if peak else fmt
        colors = directions()
        text(p, QRectF(0, 0, self.width() * 0.4, 26), v.rows[idx][0], 16, "ink", True)
        for j, color in enumerate(colors):
            text(
                p,
                QRectF(self.width() * (0.40 + 0.3 * j), 0, self.width() * 0.3, 26),
                ("↓  ", "↑  ")[j] + format_value(v.rows[idx][1][offset + j]),
                16,
                color,
                True,
                Qt.AlignRight | Qt.AlignVCenter,
            )
        for f in (0, 0.5, 1):
            y = bottom - f * (bottom - top)
            p.setPen(QColor(skin.INK["hair"]))
            p.drawLine(left, int(y), self.width() - 6, int(y))
            text(p, QRectF(0, y - 10, left - 6, 20), format_value(scale * f) if f else "0", 12)
        self.bands = []
        for j, i in enumerate(order):
            name, values = v.rows[i]
            x = left + j * width
            band = QRectF(x, top - 6, width, bottom - top + 32)
            self.bands.append((band, i))
            p.setPen(Qt.NoPen)
            if i == idx:
                p.setBrush(QColor(skin.INK["wash"]))
                p.drawRoundedRect(band.adjusted(2, 0, -2, 0), 10, 10)
            bar = min(23, width * 0.25)
            for k, color in enumerate(colors):
                val = values[offset + k]
                if not val:
                    continue
                h = max(2, (bottom - top) * val / scale)
                p.setBrush(QColor(color))
                p.drawRoundedRect(
                    QRectF(x + width / 2 + (2 if k else -bar - 2), bottom - h, bar, h), 3, 3
                )
            tick = name[5:] if v.mode.currentIndex() == 0 else name
            text(
                p,
                QRectF(x + 3, bottom + 1, width - 6, 24),
                tick,
                12,
                "ink" if i == idx else "muted",
                i == idx,
                Qt.AlignCenter,
            )
        p.end()


class Periods(View):
    def __init__(self, w):
        super().__init__(
            w,
            "Статистика трафика",
            ["Период", "Скачано", "Отдано", "Пик ↓", "Пик ↑", "Объём"],
            "periods",
        )
        self.resize(842, 638)
        self.rows = []
        self.mode = QComboBox()
        self.mode.setAccessibleName(tr("Период"))
        self.mode.addItems([tr(s) for s in ("По дням", "По месяцам", "По категориям")])
        self.measure = QComboBox()
        self.measure.setAccessibleName(tr("Показатель"))
        self.measure.addItems([tr("Трафик"), tr("Пиковая скорость")])
        self.top.addWidget(self.mode)
        self.top.addWidget(self.measure)
        self.top.addStretch()
        self.top.addWidget(
            skin.label(
                tr("С удалёнными" if self.e.c.get("include_removed", True) else "Без удалённых"),
                "muted",
            )
        )
        self.plot = Comparison(self)
        self.layout().insertWidget(2, self.plot)
        self.mode.currentIndexChanged.connect(self.refresh)
        self.measure.currentIndexChanged.connect(self.select)
        self.table.currentItemChanged.connect(self.select)
        self.note.setText(
            tr(
                "С момента обновления. Пик — максимальная скорость одной задачи. Хранятся до 366 дней активности."
            )
        )
        self.refresh()

    def caption(self, index):
        key, vals = self.rows[index]
        render = speed if self.measure.currentIndex() else fmt
        offset = 2 * self.measure.currentIndex()
        return key + "   ↓ " + render(vals[offset]) + "   ↑ " + render(vals[offset + 1])

    def select(self, *_):
        idx = self.table.indexOfTopLevelItem(self.table.currentItem())
        self.plot.setAccessibleDescription(self.caption(idx) if idx >= 0 else "")
        self.plot.update()

    def refresh(self):
        mode = self.mode.currentIndex()
        self.table.clear()
        self.table.headerItem().setText(0, tr("Категория" if mode == 2 else "Период"))
        self.rows = [
            (tr(key) if key == "Без категории" else key, values)
            for key, values in records.periods(self.e.c, mode)
        ]
        biggest = max([1] + [a + b for _, (a, b, _, _) in self.rows])
        for key, (a, b, c, d) in self.rows:
            item = QTreeWidgetItem(self.table, [key, fmt(a), fmt(b), speed(c), speed(d)])
            item.setToolTip(0, key)
            bar = QProgressBar()
            bar.setObjectName("capacity")
            bar.setTextVisible(False)
            bar.setRange(0, 1000)
            bar.setValue(int(1000 * (a + b) / biggest))
            bar.setToolTip(fmt(a + b))
            cell = QWidget()
            row = QHBoxLayout(cell)
            row.setContentsMargins(5, 0, 6, 0)
            row.addWidget(bar)
            self.table.setItemWidget(item, 5, cell)
        self.plot.setVisible(bool(self.rows))
        self.show_results()
        if self.rows:
            self.table.setCurrentItem(self.table.topLevelItem(0))
        self.plot.update()


def diagnose(e, status):
    incoming = sum(s.download_payload_rate for s, _ in status.values())
    capacity = e.c["line_down"] * 125000
    limit = e.rates.get("download_rate_limit", 0)
    active = [(k, s) for k, (s, state) in status.items() if not s.paused and not s.is_finished]
    if not e.online:
        return "Нет выбранного интерфейса. Проверьте подключение."
    if any(state == "Мало места" for s, state in status.values()):
        return "Недостаточно места на диске."
    if any(state == "Выбор файлов" for s, state in status.values()) and not active:
        return "Подтвердите выбор файлов."
    if not active:
        return "Нет активных загрузок."
    if limit and incoming >= 0.9 * limit:
        return "Скорость близка к лимиту клиента."
    if capacity and incoming >= 0.9 * capacity:
        return "Канал почти полностью занят загрузками."
    if any(
        e.jobs[k]["down"] and s.download_payload_rate >= e.jobs[k]["down"] * 1024 * 0.9
        for k, s in active
    ):
        return "Достигнут лимит отдельной задачи."
    if not sum(s.num_peers for k, s in active):
        return "Нет подключённых пиров. Проверьте трекеры."
    if not sum(s.num_seeds for k, s in active):
        return "Нет подключённых сидов. Доступность частей может быть ограничена."
    return "Явного ограничения не видно. Скорость зависит и от отдачи пиров."


class Diagnostics(View):
    def __init__(self, w):
        super().__init__(w, "Диагностика скорости", ["Показатель", "Значение"], "diagnose")
        self.note.setObjectName("insight")
        self.resize(760, 634)
        self.table.header().setSectionResizeMode(1, QHeaderView.Stretch)
        self.capacity = QProgressBar()
        self.capacity.setObjectName("capacity")
        self.capacity.setAccessibleName(tr("Загрузка канала"))
        self.capacity.setTextVisible(False)
        self.layout().insertWidget(self.layout().indexOf(self.table), self.capacity)
        self.control_paths = channel_ui.PathsView(self)
        self.control_caption = channel_ui.label("Контрольные узлы, не сервер матча")
        for widget in (self.control_caption, self.control_paths):
            self.layout().insertWidget(self.layout().indexOf(self.table), widget)
        button(self.bottom, "Лимиты и замер канала", self.limits, "speed")
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(1000)
        self.refresh()

    def limits(self):
        self.accept()
        self.w.settings(True)

    def refresh(self):
        e = self.e
        rates = [s for s, state in self.w.status.values()]
        total = sum(s.download_payload_rate for s in rates)
        cap = e.c["line_down"]
        self.note.setText(tr("Пауза торрентов") if e.gov.hold else tr(diagnose(e, self.w.status)))
        paths = e.gov.paths
        for widget in (self.control_caption, self.control_paths):
            widget.setVisible(channel_ui.mode(e) in (1, 2))
        self.control_caption.setText(channel_ui.path_caption(paths))
        self.control_paths.update()
        summary = channel_ui.state(e)
        if channel_ui.mode(e) in (1, 2):
            summary += f"   × {round(e.gov.scale * 100)}%"

        def timing(i):
            ms = paths.last[i]
            if ms is None:
                return "—"
            jitter = paths.spread[i]
            change = "" if paths.base[i] is None else f"    Δ {ms - paths.base[i]:+.1f} " + tr("мс")
            return (
                f"{ms:g} "
                + tr("мс")
                + change
                + (
                    "    " + tr("Джиттер") + f" {jitter:.1f} " + tr("мс")
                    if jitter is not None
                    else ""
                )
            )

        self.capacity.setVisible(bool(cap))
        if cap:
            self.capacity.setValue(min(100, round(total / (cap * 1250))))
        for i, (key, value) in enumerate(
            [
                (
                    "Приём",
                    speed(total)
                    + "   ·   "
                    + quantity(decimal(total / 125000) + " " + tr("Мбит/с")),
                ),
                (
                    "Тихий режим",
                    tr(
                        "Включён вручную"
                        if e.c["alt"]
                        else "По расписанию"
                        if e.alt
                        else "Выключен"
                    ),
                ),
                ("Канал", str(cap) + " " + tr("Мбит/с") if cap else tr("Не измерен")),
                ("Загрузка канала", quantity(decimal(total / (cap * 1250)) + " %") if cap else "—"),
                (
                    "Лимит клиента",
                    speed(e.rates["download_rate_limit"])
                    if e.rates["download_rate_limit"]
                    else "∞",
                ),
                ("Сиды", sum(s.num_seeds for s in rates)),
                ("Пиры", sum(s.num_peers for s in rates)),
                ("Другие приложения, оценка", speed(e.gov.external[0]) if e.c["share"] else "—"),
                (
                    "Привязка",
                    e.effective_ip
                    or tr("Нет прямого подключения" if e.c["direct"] else "Все интерфейсы"),
                ),
                ("Очередь проверки", len(e.checks.waiting)),
                ("Параллельные проверки", len(e.checks.active)),
                ("Игровой режим", summary),
                ("TCP · 1.1.1.1", timing(0)),
                ("TCP · 8.8.8.8", timing(1)),
                ("Шлюз", timing(2)),
                ("VPN", self.w.route_health.text()),
            ]
        ):
            row = self.table.topLevelItem(i)
            if row is None:
                row = QTreeWidgetItem(self.table, [tr(key)])
                glyph = (
                    "down",
                    "quiet",
                    "network",
                    "diagnose",
                    "speed",
                    "send",
                    "peers",
                    "active",
                    "network",
                    "queue",
                    "disk",
                    "speed",
                    "network",
                    "network",
                    "network",
                    "network",
                )[i]
                row.setIcon(0, skin.icon(glyph, skin.INK["primary"]))
            row.setText(1, str(value))


def duplicate(w, name, category, archived=False):
    box = QMessageBox(w)
    box.setWindowTitle(tr("История загрузок" if archived else "В списке"))
    box.setTextFormat(Qt.PlainText)
    box.setIconPixmap(skin.icon("past" if archived else "info", skin.INK["primary"]).pixmap(34, 34))
    box.setText(
        tr(
            "Эта раздача уже была в истории. Добавить снова?"
            if archived
            else "Эта раздача уже есть в списке."
        )
    )
    box.setInformativeText(name + ("\n" + tr("Категория") + " · " + category if category else ""))
    if archived:
        yes = box.addButton(tr("Скачать снова"), QMessageBox.AcceptRole)
        cancel = box.addButton(tr("Отмена"), QMessageBox.RejectRole)
        box.setDefaultButton(cancel)
    else:
        box.addButton(tr("Закрыть"), QMessageBox.RejectRole)
    box.exec()
    return archived and box.clickedButton() is yes


def open_view(w, kind):
    d = kind(w)
    try:
        d.exec()
    finally:
        if hasattr(d, "timer"):
            d.timer.stop()
        if hasattr(d, "cancel"):
            d.cancel.set()
        d.deleteLater()


class FindData(View):
    def __init__(self, w):
        super().__init__(w, "Найти скачанные файлы…", ["Папка загрузки"], "find_data")
        self.task = QComboBox()
        self.task.setAccessibleName(tr("Название"))
        self.task.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.task.setMinimumContentsLength(12)
        self.top.addWidget(self.task, 1)
        self.origin = skin.label("", "pathList")
        self.origin.setTextFormat(Qt.PlainText)
        self.origin.setProperty("literal", True)
        self.origin.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
        self.origin.setWordWrap(True)
        self.origin.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.layout().insertWidget(2, self.origin)
        for k, j in self.e.jobs.items():
            h = self.e.handles.get(k)
            self.task.addItem(j.get("alias") or (h.status().name if h else k), k)
        if w.selected():
            self.task.setCurrentIndex(self.task.findData(w.selected()[0]))
        self.task.currentIndexChanged.connect(self.start)
        button(self.top, "Поиск в папке…", self.choose)
        self.confirm = button(
            self.bottom, "Привязать и проверить", lambda: w.safe(self.bind), "check"
        )
        self.table.itemSelectionChanged.connect(
            lambda: self.confirm.setEnabled(bool(self.table.selectedItems()))
        )
        self.cancel = threading.Event()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(150)
        self.start()

    def format_question(self, box):
        label = box.findChild(QLabel, "qt_msgbox_label")
        if label:
            label.setMinimumWidth(min(510, self.width() - 160))
        box.button(QMessageBox.Yes).setText(tr("Привязать и проверить"))
        box.button(QMessageBox.No).setText(tr("Отмена"))

    def choose(self):
        path = QFileDialog.getExistingDirectory(self, tr("Поиск в папке…"))
        if path:
            self.start(folder=path)

    def start(self, *_, folder=None):
        import tempfile

        self.cancel.set()
        self.confirm.setEnabled(False)
        self.origin.hide()
        self.table.clear()
        self.cancel = threading.Event()
        self.out = queue.Queue()
        k = self.task.currentData()
        e = self.e
        h = e.handles.get(k)
        try:
            if not k:
                raise ValueError("Нет задач")
            self.params = None
            roots = [e.c["dest"], *e.c.get("category_paths", {}).values()]
            if h:
                self.ti = h.torrent_file()
                priorities = h.get_file_priorities()
                roots.append(h.status().save_path)
            else:
                self.params = read_task(e.folder / (k + ".resume"), e.jobs[k].get("hashes"))
                self.ti = self.params.ti
                priorities = self.params.file_priorities
            self.path = str(h.status().save_path if h else self.params.save_path)
            self.origin.setText(tr("Текущая папка") + "   " + quantity(self.path))
            self.origin.show()
            if not self.ti:
                raise ValueError("Нужны метаданные раздачи")
            with tempfile.TemporaryDirectory() as tmp:
                files = [
                    (p, n)
                    for i, p, n in inspect_files(self.ti, tmp)
                    if i >= len(priorities) or priorities[i]
                ]
            if not files:
                raise ValueError("Нет выбранных файлов")
        except Exception as exc:
            self.note.setText(tr(str(exc)))
            return
        self.note.setText(tr("Идёт поиск…"))

        def work(out, cancel):
            try:
                out.put(
                    storage_jobs.scan(
                        [folder]
                        if folder
                        else [r for r in roots if r and Path(r).drive.endswith(":")],
                        files,
                        cancel,
                    )
                )
            except Exception as exc:
                out.put(str(exc))

        threading.Thread(target=work, args=(self.out, self.cancel), daemon=True).start()

    def poll(self):
        try:
            result = self.out.get_nowait()
        except queue.Empty:
            return
        if isinstance(result, str):
            self.note.setText(tr(result))
            return
        for base in result:
            row = QTreeWidgetItem(self.table, [str(base)])
            row.setToolTip(0, str(base))
            row.setIcon(0, skin.icon("open", skin.INK["primary"]))
        self.note.setText(
            tr(
                "Совпали имена и размеры. Выберите папку для проверки содержимого."
                if result
                else "Совпадений нет. Выберите другую папку."
            )
        )

    def bind(self):
        row = self.table.currentItem()
        if not row:
            return
        e = self.e
        k = self.task.currentData()
        base = row.text(0)
        message = tr("Сменить путь и проверить файлы? Задача останется остановленной.")
        message += (
            "\n\n"
            + tr("Текущая папка")
            + "\n\u2066"
            + self.path
            + "\u2069\n\n"
            + tr("Новая папка")
            + "\n\u2066"
            + base
            + "\u2069"
        )
        if (
            QMessageBox.question(
                self, self.windowTitle(), message, QMessageBox.Yes | QMessageBox.No, QMessageBox.No
            )
            != QMessageBox.Yes
        ):
            return
        inspect_files(self.ti, base)
        j = e.jobs[k]
        if k not in e.handles:
            self.params.save_path = base
            j.update(paused=True, stopped=True, force=False)
            e.add(self.params, key=k)
            e.checks.request(k)
        else:
            if j.get("moving"):
                raise ValueError("Дождитесь завершения перемещения")
            e.control(k, "halt")
            h = e.handles[k]
            if Path(base) == Path(h.status().save_path):
                e.checks.request(k)
            else:
                j["moving"] = base
                try:
                    e.persist()
                    h.move_storage(base, lt.move_flags_t.reset_save_path)
                    e.relinks.add(k)
                except Exception:
                    j.pop("moving", None)
                    e.persist()
                    raise
        self.accept()
