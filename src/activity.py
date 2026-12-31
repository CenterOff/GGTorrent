import time
from html import escape
from math import ceil, log10, floor
from bisect import bisect_left
from collections import deque
from PySide6.QtCore import Qt, QPointF, QRectF, QSize, QTimer
from PySide6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QKeySequence,
    QShortcut,
    QTextCursor,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QApplication,
    QWidget,
    QLabel,
    QHBoxLayout,
    QVBoxLayout,
    QToolButton,
    QLineEdit,
    QTreeWidget,
    QTreeWidgetItem,
    QStackedWidget,
    QAbstractItemView,
    QPlainTextEdit,
    QScrollArea,
    QGridLayout,
    QButtonGroup,
    QMenu,
)
import skin

INK = skin.INK
LEFT = Qt.AlignLeft | Qt.AlignVCenter
RIGHT = Qt.AlignRight | Qt.AlignVCenter


from lang import tr, decimal, quantity


def fmt(n):
    for unit in ("Б", "КиБ", "МиБ", "ГиБ", "ТиБ"):
        if abs(n) < 1024 or unit == "ТиБ":
            return quantity((f"{n:.0f}" if unit == "Б" else decimal(n)) + " " + tr(unit))
        n /= 1024


def speed(n):
    return quantity(fmt(n) + tr("/с"))


def directions():
    if QApplication.instance().ggDark:
        return "#64baff", "#45dba4"
    return "#2c6acf", "#006745"


def text(p, rect, caption, px=13, color="muted", bold=False, align=LEFT):
    f = p.font()
    f.setPixelSize(px)
    f.setWeight(QFont.DemiBold if bold else QFont.Normal)
    p.setFont(f)
    p.setPen(QColor(INK.get(color, color)))
    caption = p.fontMetrics().elidedText(str(caption), Qt.ElideRight, max(0, int(rect.width())))
    p.drawText(rect, align, caption)


def box(parent):
    parent.setObjectName("activity")
    outer = QVBoxLayout(parent)
    outer.setContentsMargins(11, 10, 11, 5)
    outer.setSpacing(6)
    return outer


def tool(caption, hint, toggle=False):
    b = QToolButton()
    b.setText(tr(caption))
    b.setToolTip(tr(hint))
    b.setAccessibleName(tr(hint))
    b.setCheckable(toggle)
    b.setFocusPolicy(Qt.StrongFocus)
    return b


class Switch(QWidget):
    def __init__(self, names, current):
        super().__init__()
        self.setObjectName("switch")
        self.setAttribute(Qt.WA_StyledBackground)
        self.group = QButtonGroup(self)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.setSpacing(1)
        for i, name in enumerate(names):
            b = tool(name, name, True)
            self.group.addButton(b, i)
            layout.addWidget(b)
        self.group.button(current).setChecked(True)


class Graph(QWidget):
    def __init__(self):
        super().__init__()
        outer = box(self)
        self.points = deque(maxlen=180)
        self.times = deque(maxlen=180)
        head = QHBoxLayout()
        self.now = QLabel()
        self.now.setObjectName("sessionTitle")
        self.values = []
        for _ in range(2):
            label = QLabel()
            label.setObjectName("measure")
            head.addWidget(label)
            head.addSpacing(10)
            self.values.append(label)
        head.addStretch()
        head.addWidget(self.now)
        head.addSpacing(8)
        self.range = Switch(["30 с", "1 мин", "3 мин"], 2)
        self.range.group.idClicked.connect(lambda _: self.plot.reset())
        head.addWidget(self.range)
        self.diagnose = tool("Диагностика", "Диагностика скорости")
        head.addWidget(self.diagnose)
        outer.addLayout(head)
        self.plot = Plot(self)
        outer.addWidget(self.plot, 1)
        self.setFocusProxy(self.plot)

    def set_minutes(self, minutes):
        self.points = deque(self.points, maxlen=minutes * 60)
        self.times = deque(self.times, maxlen=minutes * 60)
        b = self.range.group.button(2)
        b.setText(str(minutes) + " " + tr("мин"))
        b.setAccessibleName(b.text())
        b.setToolTip(tr("Вся история за выбранный период"))
        self.range.group.button(1).setVisible(minutes > 1)
        if minutes == 1 and self.range.group.checkedId() == 1:
            b.setChecked(True)
        self.plot.reset()

    def sample(self, down, up):
        self.times.append(time.time())
        self.points.append((down, up))
        if self.isVisible():
            self.plot.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.now.setVisible(self.width() > 935)
        self.diagnose.setToolButtonStyle(
            Qt.ToolButtonTextBesideIcon if self.width() > 780 else Qt.ToolButtonIconOnly
        )
        self.plot.update()


class Plot(QWidget):
    def __init__(self, graph):
        super().__init__(graph)
        self.graph = graph
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName(
            tr("Скорость передачи. Стрелки перемещают курсор, End возвращает текущие данные.")
        )
        self.setMinimumHeight(78)
        self.cursor_time = None
        self.stamps = []
        self.left = 0
        self.right = 1

    def reset(self):
        self.cursor_time = None
        self.update()

    def leaveEvent(self, event):
        self.reset()

    def mouseMoveEvent(self, event):
        if self.stamps:
            frac = max(0.0, min(1.0, (event.position().x() - self.left) / (self.right - self.left)))
            self.cursor_time = self.begin + frac * self.span
            self.update()

    def keyPressEvent(self, event):
        key = event.key()
        if key in (Qt.Key_End, Qt.Key_Escape):
            self.reset()
        elif key in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Home) and self.stamps:
            index = self.closest() + (-1 if key == Qt.Key_Left else 1)
            if key == Qt.Key_Home:
                index = 0
            self.cursor_time = self.stamps[max(0, min(index, len(self.stamps) - 1))]
            self.update()
        else:
            super().keyPressEvent(event)

    def closest(self):
        if self.cursor_time is None:
            return len(self.stamps) - 1
        i = bisect_left(self.stamps, self.cursor_time)
        if i and (
            i == len(self.stamps)
            or self.cursor_time - self.stamps[i - 1] < self.stamps[i] - self.cursor_time
        ):
            i -= 1
        return i

    def paintEvent(self, event):
        g = self.graph
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        self.span = (30, 60, g.points.maxlen)[g.range.group.checkedId()]
        end = g.times[-1] if g.times else time.time()
        self.begin = end - self.span
        pairs = [(t, z) for t, z in zip(g.times, g.points) if t >= self.begin]
        self.stamps = [t for t, z in pairs]
        index = self.closest()
        stamp, current = pairs[index] if pairs else (end, (0, 0))
        colors = directions()
        narrow = g.width() < 880
        for i, label in enumerate(g.values):
            suffix = tr(("Приём", "Отдача")[i]) + "   " if not narrow else ""
            label.setText(("↓  ", "↑  ")[i] + suffix + speed(current[i]))
            skin.tint(label, colors[i])
        g.now.setText(time.strftime("%H:%M:%S", time.localtime(stamp)))
        self.setAccessibleDescription(
            g.now.text() + "   ↓ " + speed(current[0]) + "   ↑ " + speed(current[1])
        )
        self.left, self.right = 92, max(100, self.width() - 10)
        width = self.right - self.left
        bottom, top = self.height() - 26, 12
        high = max((max(z) for _, z in pairs), default=0)
        tick_count = 3 if self.height() >= 129 else 2
        unit = 1024 ** max(0, (max(1, int(high)).bit_length() - 1) // 10)
        step = max(1, high * 1.04) / unit / tick_count
        granularity = 10 ** floor(log10(step)) / 2
        ceiling = ceil(step / granularity) * granularity * unit * tick_count if high else 0
        for i in range(tick_count + 1):
            y = bottom - (bottom - top) * i / tick_count
            text(
                p,
                QRectF(0, y - 10, 81, 20),
                (speed(ceiling * i / tick_count) if high else "") if i else "0",
                12,
                align=RIGHT,
            )
            p.setPen(QPen(QColor(INK["hair"]), 1))
            p.drawLine(QPointF(self.left, y), QPointF(self.right, y))
        labels = 6 if width >= 660 else 3
        for i in range(labels + 1):
            pos = self.left + width * i / labels
            caption = time.strftime("%H:%M:%S", time.localtime(self.begin + self.span * i / labels))
            text(
                p,
                QRectF(min(pos - 36, self.right - 68), bottom + 5, 72, 20),
                caption,
                12,
                align=Qt.AlignCenter,
            )
        if not high:
            msg = (
                "Передача пока не началась" if len(pairs) < 2 else "За этот период передачи не было"
            )
            bg = QRectF(self.left + width / 2 - 137, (top + bottom) / 2 - 15, 274, 30)
            p.fillRect(bg, QColor(INK["canvas"]))
            text(p, bg, tr(msg), 14, align=Qt.AlignCenter)
        if pairs:
            xs = [self.left + (t - self.begin) * width / self.span for t, z in pairs]
            if self.cursor_time is not None:
                p.setPen(QPen(QColor(INK["muted"]), 1, Qt.DashLine))
                p.drawLine(QPointF(xs[index], top), QPointF(xs[index], bottom))
            for k, color in enumerate(colors):
                if not any(z[k] for t, z in pairs):
                    continue
                ys = [bottom - z[k] * (bottom - top) / ceiling for t, z in pairs]
                curve = QPainterPath(QPointF(xs[0], ys[0]))
                for j in range(1, len(xs)):
                    if xs[j] - xs[j - 1] > 4 * width / self.span:
                        curve.lineTo(xs[j - 1], bottom)
                        curve.lineTo(xs[j], bottom)
                    curve.lineTo(xs[j], ys[j])
                area = QPainterPath(curve)
                area.lineTo(xs[-1], bottom)
                area.lineTo(xs[0], bottom)
                area.closeSubpath()
                fill = QLinearGradient(0, top, 0, bottom)
                a = QColor(color)
                a.setAlpha(63)
                fill.setColorAt(0, a)
                a.setAlpha(4)
                fill.setColorAt(1, a)
                p.fillPath(area, fill)
                p.setPen(QPen(QColor(color), 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.setBrush(Qt.NoBrush)
                p.drawPath(curve)
                p.setPen(QPen(QColor(INK["canvas"]), 2))
                p.setBrush(QColor(color))
                p.drawEllipse(QPointF(xs[index], ys[index]), 4.6, 4.6)
            if self.cursor_time is not None and not g.now.isVisible():
                r = QRectF(min(self.right - 80, max(self.left, xs[index] - 40)), 0, 80, 22)
                p.fillRect(r, QColor(INK["group"]))
                text(p, r, g.now.text(), 12, "ink", True, Qt.AlignCenter)
        if self.hasFocus():
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(INK["primary"]), 1))
            p.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 8, 8)
        p.end()


class Traffic(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(82)
        self.total = (0, 0)
        self.average = self.peaks = (0, 0)
        self.connections = (0, 0)
        self.faults = self.repeated = 0

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        wide = w >= 865
        cols = int(w * 0.68) if wide else w
        extent = min(150, h - (6 if h < 124 else 16), int(cols * 0.23))
        x = extent + 26
        y = (h - extent) / 2
        circle = QRectF(8, y, extent, extent)
        band = 8 if extent < 112 else 12
        inset = band / 2 + 1
        ring = circle.adjusted(inset, inset, -inset, -inset)
        colors = directions()
        total = sum(self.total)
        p.setPen(QPen(QColor(INK["group"]), band))
        p.drawEllipse(ring)
        angle = 90 * 16
        if total:
            for n, color in zip(self.total, colors):
                arc = round(5760 * n / total)
                gap = min(48, arc // 5) if all(self.total) else 0
                p.setPen(QPen(QColor(color), band, Qt.SolidLine, Qt.FlatCap))
                p.drawArc(ring, angle - gap // 2, -arc + gap)
                angle -= arc
        if extent < 110:
            value, unit = fmt(total).strip("\u2066\u2069").split()
            text(p, QRectF(8, h / 2 - 19, extent, 20), value, 14, "ink", True, Qt.AlignCenter)
            text(p, QRectF(8, h / 2, extent, 17), unit, 11, align=Qt.AlignCenter)
        else:
            text(p, QRectF(8, h / 2 - 23, extent, 20), tr("Трафик"), 12, align=Qt.AlignCenter)
            text(
                p,
                QRectF(8, h / 2 - 4, extent, 26),
                fmt(total),
                18 if extent >= 138 else 15,
                "ink",
                True,
                Qt.AlignCenter,
            )
        row = min(58, (h - 34) / 2)
        t = (h - 2 * row - 28) / 2
        avail = cols - x - 12
        for j, cap in enumerate(
            ["За всё время", "Ср. за сеанс", "Пик за сеанс" if avail > 470 else "Пик"]
        ):
            text(p, QRectF(x + avail * j / 3, t, avail / 3 - 4, 22), tr(cap), 13)
        for i, color in enumerate(colors):
            top = t + 28 + i * row
            skin.drawIcon(p, ("down", "up")[i], int(x), int(top + row / 2 - 10), color, 20)
            label = avail >= 500 and row >= 48
            if label:
                text(p, QRectF(x + 23, top + 4, avail / 3 - 24, 18), tr(("Приём", "Отдача")[i]), 12)
            text(
                p,
                QRectF(x + 23, top + (9 if label else 0), avail / 3 - 24, row),
                fmt(self.total[i]),
                18 if avail > 455 else 14,
                "ink",
                True,
            )
            for j, values in enumerate((self.average, self.peaks), 1):
                text(
                    p,
                    QRectF(x + avail * j / 3, top, avail / 3 - 3, row),
                    speed(values[i]),
                    15 if avail > 460 else 13,
                    "body",
                    True,
                )
        p.setPen(QPen(QColor(INK["hair"]), 1))
        p.drawLine(QPointF(x, t + 28 + row), QPointF(cols - 16, t + 28 + row))
        if wide:
            p.drawLine(QPointF(cols, 11), QPointF(cols, h - 11))
            dist = min(39, (h - 12) / 4)
            for i, (cap, value) in enumerate(
                zip(
                    ("Сиды", "Другие пиры", "Ошибки хеша", "Повторные данные"),
                    (*self.connections, fmt(self.faults), fmt(self.repeated)),
                )
            ):
                yy = (h - dist * 4) / 2 + dist * i
                text(p, QRectF(cols + 26, yy, w - cols - 134, dist), tr(cap))
                text(p, QRectF(w - 111, yy, 103, dist), value, 14, "ink", True, RIGHT)
        p.end()


class Metrics(QScrollArea):
    def __init__(self):
        super().__init__()
        self.setWidgetResizable(True)
        self.setWidget(QWidget())
        self.groups = QHBoxLayout(self.widget())
        self.groups.setContentsMargins(2, 0, 14, 2)
        self.grids = (QGridLayout(), QGridLayout())
        for grid in self.grids:
            grid.setColumnStretch(1, 1)
            grid.setHorizontalSpacing(12)
            grid.setVerticalSpacing(3)
            self.groups.addLayout(grid, 1)
        self.fields = []
        self.columns = 0

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.arrange()

    def arrange(self):
        columns = 2 if self.width() >= 930 else 1
        if columns == self.columns:
            return
        self.columns = columns
        self.groups.setDirection(
            self.groups.Direction.LeftToRight if columns == 2 else self.groups.Direction.TopToBottom
        )
        self.groups.setSpacing(44 if columns == 2 else 3)
        QTimer.singleShot(0, self, self.reflow)

    def reflow(self):
        self.groups.invalidate()
        self.groups.setGeometry(self.widget().rect())

    def refresh(self, pairs):
        for i, (cap, body) in enumerate(pairs):
            if i >= len(self.fields):
                name = QLabel(tr(cap))
                name.setWordWrap(True)
                name.setObjectName("muted")
                value = QLabel()
                value.setObjectName("metric")
                value.setTextFormat(Qt.PlainText)
                value.setTextInteractionFlags(
                    Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard
                )
                value.setWordWrap(i == 5)
                value.setAlignment(RIGHT)
                name.setBuddy(value)
                self.fields.append((name, value))
                grid = self.grids[i // 8]
                grid.addWidget(name, i % 8, 0)
                grid.addWidget(value, i % 8, 1)
            body = tr(body)
            value = self.fields[i][1]
            if value.text() != str(body) and not value.hasSelectedText():
                value.setText(str(body))
        self.arrange()


class Statistics(QWidget):
    def __init__(self):
        super().__init__()
        self.raw = QPlainTextEdit()
        self.raw.setReadOnly(True)
        self.raw.setAccessibleName("Все показатели сеанса")
        outer = box(self)
        head = QHBoxLayout()
        self.uptime = QLabel()
        self.uptime.setObjectName("sessionTitle")
        head.addWidget(self.uptime)
        head.addStretch()
        self.include_removed = QCheckBox(tr("С удалёнными"))
        self.include_removed.setAccessibleDescription(
            tr(
                "Включать трафик удалённых задач в итоги и графики по периодам. На текущий сеанс не влияет."
            )
        )
        self.include_removed.setChecked(True)
        self.periods = tool("Периоды", "Статистика трафика")
        head.addWidget(self.periods)
        head.addWidget(self.include_removed)
        self.plain = tool("Текст", "Показать исходный отчёт", True)
        self.plain.hide()
        head.addWidget(self.plain)
        self.toggle = tool("Подробнее", "Показать все технические показатели", True)
        head.addWidget(self.toggle)
        outer.addLayout(head)
        self.pages = QStackedWidget()
        self.chart = Traffic()
        area = QScrollArea()
        area.setObjectName("traffic")
        area.setWidgetResizable(True)
        area.setWidget(self.chart)
        self.pages.addWidget(area)
        self.metrics = Metrics()
        self.pages.addWidget(self.metrics)
        self.pages.addWidget(self.raw)
        self.plain.toggled.connect(lambda checked: self.pages.setCurrentIndex(2 if checked else 1))
        outer.addWidget(self.pages, 1)
        self.toggle.toggled.connect(self.switch)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.uptime.setVisible(self.width() > 790)
        self.periods.setToolButtonStyle(
            Qt.ToolButtonTextBesideIcon if self.width() > 670 else Qt.ToolButtonIconOnly
        )

    def switch(self, checked):
        self.plain.setVisible(checked)
        self.plain.setChecked(False)
        self.pages.setCurrentIndex(int(checked))
        self.toggle.setText(tr("Обзор" if checked else "Подробнее"))
        self.toggle.setAccessibleName(tr("Обзор сеанса" if checked else "Все показатели сеанса"))
        self.toggle.setToolTip(self.toggle.accessibleName())

    def refresh(self, client, report):
        seconds = max(1, int(time.monotonic() - client.started))
        self.uptime.setText(
            tr("Сеанс") + f"   {seconds // 3600:02}:{seconds // 60 % 60:02}:{seconds % 60:02}"
        )
        z = self.chart
        z.average = tuple(n / seconds for n in client.e.traffic)
        z.peaks = tuple(client.e.peaks)
        sts = [s for s, _ in client.status.values()]
        archived = client.e.c.get("removed_traffic", (0, 0))
        rows = [job.get("traffic", (0, 0)) for job in client.e.jobs.values()]
        current = (sum(row[0] for row in rows), sum(row[1] for row in rows))
        z.total = (
            tuple(a + b for a, b in zip(current, archived))
            if self.include_removed.isChecked()
            else current
        )
        z.connections = (
            sum(s.num_seeds for s in sts),
            sum(max(0, s.num_peers - s.num_seeds) for s in sts),
        )
        z.faults = sum(s.total_failed_bytes for s in sts)
        z.repeated = sum(s.total_redundant_bytes for s in sts)
        e = client.e

        def duplex(values, formatter):
            return f"↓ {formatter(values[0])}     ↑ {formatter(values[1])}"

        self.metrics.refresh(
            [
                ("За всё время", duplex(z.total, fmt)),
                ("За сеанс", duplex(e.traffic, fmt)),
                ("Средняя скорость", duplex(z.average, speed)),
                ("Пиковая скорость", duplex(z.peaks, speed)),
                (
                    "Прочий трафик ПК, оценка",
                    duplex(e.gov.external, speed) if e.c["share"] else "Учёт выключен",
                ),
                ("Регулировка скорости", e.gov.note or "Выключена"),
                ("Множитель", f"{e.gov.scale:.0%}" if e.gov.baseline is not None else "—"),
                ("Базовая задержка", f"{e.gov.baseline} мс" if e.gov.baseline is not None else "—"),
                ("Подключения к сидам", z.connections[0]),
                ("Другие пиры", z.connections[1]),
                ("Ошибки хеширования", fmt(z.faults)),
                ("Повторные данные", fmt(z.repeated)),
                ("Потоки проверки", e.c["hash_threads"]),
                ("Очередь записи", fmt(e.ctrl.window)),
                (
                    "Простой до смены задачи",
                    str(e.c["stall_seconds"]) + " " + tr("с")
                    if e.c["stall_seconds"]
                    else "Обычная очередь",
                ),
            ]
        )
        report = tr("За всё время") + "   " + duplex(z.total, fmt) + "\n" + report
        z.setAccessibleName(report)
        z.update()
        if report != self.raw.toPlainText() and not self.raw.textCursor().hasSelection():
            bar = self.raw.verticalScrollBar()
            offset = bar.value()
            self.raw.setPlainText(report)
            bar.setValue(offset)


class Journal(QWidget):
    def __init__(self):
        super().__init__()
        outer = box(self)
        header = QHBoxLayout()
        self.filters = Switch(["Все", "Готово", "Ошибки"], 0)
        self.filters.group.idClicked.connect(lambda _: self.apply())
        self.query = QLineEdit()
        self.query.setAccessibleName("Поиск в журнале")
        self.query.setPlaceholderText("Поиск в журнале")
        self.query.setClearButtonEnabled(True)
        skin.searchBox(self.query)
        self.query.setMaximumWidth(360)
        self.query.textChanged.connect(self.apply)
        self.total = QLabel()
        self.total.setObjectName("muted")
        self.toggle = tool("Текст", "Открыть исходный журнал", True)
        header.addWidget(self.filters)
        header.addSpacing(6)
        header.addWidget(self.total)
        header.addStretch()
        header.addWidget(self.query, 1)
        header.addWidget(self.toggle)
        outer.addLayout(header)
        self.raw = QPlainTextEdit()
        self.raw.setReadOnly(True)
        self.raw.setAccessibleName("Полный журнал")
        self.table = QTreeWidget()
        self.table.setObjectName("events")
        self.table.setColumnCount(3)
        self.table.setHeaderLabels(["Время", "Событие", "Сообщение"])
        self.table.setAccessibleName("Журнал событий")
        self.table.setRootIsDecorated(False)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.setUniformRowHeights(True)
        self.table.header().setSectionsMovable(False)
        self.table.setColumnWidth(0, 95)
        self.table.setColumnWidth(1, 146)
        self.table.setIconSize(QSize(18, 18))
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.menu)
        self.table.itemActivated.connect(self.reveal)
        self.copy = QShortcut(QKeySequence.Copy, self.table)
        self.copy.setContext(Qt.WidgetShortcut)
        self.copy.activated.connect(self.copy_selected)
        self.none = QLabel("Пока нет событий")
        self.none.setObjectName("muted")
        self.none.setAlignment(Qt.AlignCenter)
        self.stack = QStackedWidget()
        for widget in (self.table, self.raw, self.none):
            self.stack.addWidget(widget)
        outer.addWidget(self.stack, 1)
        self.toggle.toggled.connect(self.raw_mode)
        self.count = 0
        self.setMaximumBlockCount(500)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.total.setVisible(self.width() > 730 and not self.toggle.isChecked())
        self.table.setColumnWidth(1, 118 if self.width() < 660 else 146)

    def raw_mode(self, checked):
        for v in (self.filters, self.query):
            v.setVisible(not checked)
        self.total.setVisible(self.width() > 730 and not checked)
        self.toggle.setText("События" if checked else "Текст")
        self.toggle.setAccessibleName("Показать события" if checked else "Открыть исходный журнал")
        self.toggle.setToolTip(self.toggle.accessibleName())
        self.update_count()

    def reveal(self, item, column):
        self.toggle.setChecked(True)
        self.raw.setFocus()
        block = self.raw.document().findBlockByNumber(self.table.indexOfTopLevelItem(item))
        cur = QTextCursor(block)
        cur.movePosition(QTextCursor.EndOfBlock, QTextCursor.KeepAnchor)
        self.raw.setTextCursor(cur)
        self.raw.centerCursor()

    def menu(self, pos):
        m = QMenu(self.table)
        a = m.addAction("Копировать")
        a.setEnabled(bool(self.table.selectedItems()))
        a.triggered.connect(self.copy_selected)
        m.addAction("Выбрать всё").triggered.connect(self.table.selectAll)
        m.exec(self.table.viewport().mapToGlobal(pos))

    def copy_selected(self):
        items = sorted(self.table.selectedItems(), key=self.table.indexOfTopLevelItem)
        if items:
            QApplication.clipboard().setText("\n".join(item.data(0, Qt.UserRole) for item in items))

    def maximumBlockCount(self):
        return self.raw.maximumBlockCount()

    def setMaximumBlockCount(self, n):
        self.raw.setMaximumBlockCount(n)
        self.trim()

    def trim(self):
        while (
            self.maximumBlockCount() and self.table.topLevelItemCount() > self.maximumBlockCount()
        ):
            hidden = self.table.topLevelItem(0).isHidden()
            self.table.takeTopLevelItem(0)
            if not hidden:
                self.count -= 1
        self.update_count()

    def matches(self, item):
        value = self.filters.group.checkedId()
        return (
            not value or item.data(1, Qt.UserRole) == value
        ) and self.query.text().casefold().strip() in item.data(0, Qt.UserRole).casefold()

    def apply(self, *args):
        self.count = 0
        self.table.setUpdatesEnabled(False)
        try:
            for i in range(self.table.topLevelItemCount()):
                item = self.table.topLevelItem(i)
                show = self.matches(item)
                item.setHidden(not show)
                self.count += int(show)
        finally:
            self.table.setUpdatesEnabled(True)
        self.update_count()

    def update_count(self):
        total = self.table.topLevelItemCount()
        self.total.setText(str(self.count) if total == self.count else f"{self.count} из {total}")
        self.none.setText("По вашему запросу ничего не найдено" if total else "Пока нет событий")
        self.stack.setCurrentIndex(1 if self.toggle.isChecked() else 0 if self.count else 2)

    def appendPlainText(self, line, failed=False):
        self.raw.appendPlainText(line)
        bar = self.table.verticalScrollBar()
        follow = bar.value() >= bar.maximum() - 1
        for n, raw in enumerate(line.split("\n")):
            stamp, body = (raw[:8], raw[9:]) if n == 0 else ("", raw)
            if not n:
                if failed or body.casefold().startswith(
                    ("ошибка", "сбой", "не удалось", "error", "failed")
                ):
                    kind, tag, image = 2, "Ошибка", "warn"
                elif body.startswith("Завершено"):
                    kind, tag, image = 1, "Готово", "check"
                elif body.startswith(("Метаданные", "Создание", "Достигнут")):
                    kind, tag, image = 0, "Задача", "file"
                else:
                    kind, tag, image = 0, "Система", "info"
            item = QTreeWidgetItem([stamp, tag, body])
            item.setData(0, Qt.UserRole, raw)
            item.setData(1, Qt.UserRole, kind)
            item.setData(1, Qt.UserRole + 1, image)
            item.setToolTip(2, "<qt>" + escape(body) + "</qt>")
            self.color(item)
            self.table.addTopLevelItem(item)
            show = self.matches(item)
            self.count += int(show)
            item.setHidden(not show)
        self.trim()
        if follow:
            self.table.scrollToBottom()

    def color(self, item):
        key = ("primary", "up", "error")[item.data(1, Qt.UserRole)]
        item.setIcon(1, skin.icon(item.data(1, Qt.UserRole + 1), INK[key]))
        item.setForeground(1, QColor(INK[key]))
        item.setForeground(0, QColor(INK["muted"]))

    def refresh_theme(self):
        for i in range(self.table.topLevelItemCount()):
            self.color(self.table.topLevelItem(i))
