from functools import lru_cache
import json
import statistics
from presentation import instruments
from PySide6.QtCore import Qt, QRectF, QPointF, QObject, QSize
from PySide6.QtGui import QPainter, QColor, QPen, QPixmap, QIcon, QPainterPath, QLinearGradient
from PySide6.QtWidgets import QWidget, QPushButton, QToolButton, QLabel, QGridLayout, QApplication
from lang import tr, decimal, quantity
import skin
from activity import directions, text, speed

ART = skin.ROOT / "channel"
CURVES = json.loads((ART / "ease.json").read_text("utf8"))


@lru_cache(maxsize=24)
def art(key):
    return QPixmap(str(ART / (key + ".png")))


def paint(p, r, key):
    img = art(key)
    p.drawPixmap(QRectF(r), img, QRectF(img.rect()))


def label(title="", style="sub"):
    b = skin.label(tr(title), style)
    b.setWordWrap(True)
    b.setTextFormat(Qt.PlainText)
    return b


def metric(value):
    return "—" if value is None else quantity(decimal(value))


def path_names():
    return ("1.1.1.1", "8.8.8.8", tr("Шлюз"))


class MeasureButton(QPushButton):
    def __init__(self):
        super().__init__()
        self.setAutoDefault(False)
        self.setObjectName("measureButton")
        self.setFixedHeight(38)
        self.animator = QObject(self)
        self.hover = 0
        self.set_busy(False)

    def set_busy(self, busy):
        self.measuring = busy
        self.setText(tr("Отменить замер" if busy else "Измерить канал"))
        self.setAccessibleName(self.text())
        self.setMinimumWidth(max(168, self.fontMetrics().horizontalAdvance(self.text()) + 62))
        self.update()

    def fade(self, target):
        start = self.hover

        def step(value):
            self.hover = start + (target - start) * value
            self.update()

        skin.animate(self.animator, CURVES["hover"], step)

    def enterEvent(self, e):
        super().enterEvent(e)
        self.fade(1)

    def leaveEvent(self, e):
        super().leaveEvent(e)
        self.fade(0)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        r = self.rect()
        paint(
            p,
            r,
            "measure-cancel"
            if self.measuring
            else "measure-press"
            if self.isDown()
            else "measure-ready",
        )
        if self.hover and not self.measuring and not self.isDown():
            p.setOpacity(self.hover)
            paint(p, r, "measure-hover")
            p.setOpacity(1)
        if self.hasFocus() and self.property("keyFocus"):
            p.setPen(QPen(QColor("white"), 1.4))
            p.drawRoundedRect(r.adjusted(3, 3, -3, -3), 16, 16)
        p.setPen(QColor("white"))
        rtl = self.isRightToLeft()
        paint(
            p, QRectF(r.width() - 35 if rtl else 15, 9, 20, 20), "stop" if self.measuring else "meter"
        )
        p.drawText(
            r.adjusted(10 if rtl else 34, int(self.isDown()), -34 if rtl else -10, 0),
            Qt.AlignCenter,
            self.text(),
        )
        p.end()


def spark(p, r, series, color, slots):
    p.setPen(QPen(QColor(skin.INK["hair"]), 1))
    for f in (0, 0.5, 1):
        y = r.top() + f * r.height()
        p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
    if not series:
        return
    peak = max(1, max(series)) * 1.12
    path = QPainterPath()
    for i, val in enumerate(series):
        point = QPointF(
            r.left() + i * r.width() / max(slots - 1, len(series) - 1),
            r.bottom() - val * r.height() / peak,
        )
        if i:
            path.lineTo(point)
        else:
            path.moveTo(point)
    area = QPainterPath(path)
    area.lineTo(point.x(), r.bottom())
    area.lineTo(r.left(), r.bottom())
    gradient = QLinearGradient(0, r.top(), 0, r.bottom())
    tint = QColor(color)
    tint.setAlpha(63)
    gradient.setColorAt(0, tint)
    tint.setAlpha(3)
    gradient.setColorAt(1, tint)
    p.fillPath(area, gradient)
    p.setPen(QPen(QColor(color), 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    p.drawPath(path)
    p.setBrush(QColor(color))
    p.setPen(QPen(QColor(skin.INK["canvas"]), 1.5))
    p.drawEllipse(point, 3.8, 3.8)


class Plot(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(214)
        self.setMinimumWidth(368)
        self.setAccessibleName(tr("Скорость"))
        self.reset()

    def reset(self):
        self.data = [[], []]
        self.final = None
        self.direction = 0
        self.waiting = False
        self.angle = 0
        self.fraction = 0.0
        self.ceiling = 100
        skin.animate(self, [0], self.set_progress)
        self.describe()

    def describe(self):
        values = self.final or [row[-1] if row else None for row in self.data]
        self.setAccessibleDescription(
            "↓ " + metric(values[0]) + "   ↑ " + metric(values[1]) + " " + tr("Мбит/с")
        )

    def set_progress(self, value):
        self.fraction = value
        self.update()

    @property
    def waiting(self):
        return self._waiting

    @waiting.setter
    def waiting(self, value):
        if value and not getattr(self, "_waiting", False) and self.fraction:
            self.move_to(0.0)
        self._waiting = value

    def move_to(self, target):
        start = self.fraction

        def step(f):
            self.set_progress(target if f == 1 else start + (target - start) * f)

        skin.animate(self, instruments.MOTION["needle"], step)

    def waiting_step(self):
        if self.waiting and skin.enabled():
            self.angle = (self.angle + 24) % 360
            self.update()

    def point(self, up, rate):
        self.waiting = False
        self.direction = int(up)
        self.data[self.direction].append(rate)
        self.show_value(rate)

    def show_value(self, value):
        peak = max((*self.data[self.direction], value, 1))
        self.ceiling = instruments.scale_limit(peak)
        self.move_to(value / self.ceiling)
        self.describe()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        w = self.width()
        rtl = self.isRightToLeft()
        size = min(224, w * 0.45)
        colors = directions()
        active = colors[self.direction]
        instruments.face(self, p, size, active)
        x = 6 if rtl else size + 16
        width = w - size - 26
        for i, row in enumerate(self.data):
            top = i * 101 + 7
            v = self.final[i] if self.final else row[-1] if row else None
            name = ("↓  ", "↑  ")[i] + tr(("Приём", "Отдача")[i])
            value = quantity(decimal(v) + " " + tr("Мбит/с")) if v is not None else "—"
            tw = min(width * 0.6, p.fontMetrics().horizontalAdvance(value) + 24)
            left, right = (
                Qt.AlignVCenter | Qt.AlignAbsolute | Qt.AlignLeft,
                Qt.AlignVCenter | Qt.AlignAbsolute | Qt.AlignRight,
            )
            text(
                p,
                QRectF(x + tw if rtl else x, top, width - tw, 24),
                name,
                13,
                colors[i],
                True,
                right if rtl else left,
            )
            text(
                p,
                QRectF(x if rtl else x + width - tw, top, tw, 24),
                value,
                14,
                "ink",
                True,
                left if rtl else right,
            )
            spark(p, QRectF(x, top + 31, width, 55), row, colors[i], 12)
        p.end()


class Timings(QWidget):
    def __init__(self):
        super().__init__()
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(2, 1, 2, 1)
        self.grid.setVerticalSpacing(4)
        self.cells = []
        for i, title in enumerate(
            (
                tr("Задержка") + " · " + tr("мс"),
                tr("До нагрузки"),
                "↓ " + tr("Приём"),
                "↑ " + tr("Отдача"),
            )
        ):
            self.grid.addWidget(label(title), 0, i)
            self.grid.setColumnStretch(i, 1)
        for i, host in enumerate((*path_names(), tr("Джиттер") + " · 1.1.1.1")):
            self.grid.addWidget(label(host, "netLabel"), i + 1, 0)
            for j in range(3):
                cell = label("—", "netFigure")
                self.grid.addWidget(cell, i + 1, j + 1)
                self.cells.append(cell)

    def report(self, idle, down=None, up=None):
        values = []
        for i in range(3):
            base = [v[i] for v in idle if v[i] is not None]
            values.extend(
                (
                    statistics.median(base) if base else None,
                    down.latency[i] if down else None,
                    up.latency[i] if up else None,
                )
            )
        values.extend((None, down.jitter if down else None, up.jitter if up else None))
        for cell, value in zip(self.cells, values):
            cell.setText(metric(value))


def mode(engine):
    g = engine.gov
    if not g.active:
        return 0
    if g.hold:
        return 3
    return g.profile[1] if g.profile else 0


def limits(engine):
    if engine.gov.hold:
        return tr("Пауза торрентов")

    def limit(k):
        n = engine.rates[k + "load_rate_limit"]
        return speed(n) if n else "∞"

    return quantity(
        "↓ " + limit("down").replace(" ", " ") + "    ↑ " + limit("up").replace(" ", " ")
    )


def state(engine):
    g = engine.gov
    m = mode(engine)
    if not m:
        return tr("Авто" if engine.c["game_auto"] else "Выключен")
    if m == 3:
        return tr("Пауза торрентов")
    return tr("Приоритет игры" if m == 2 else "Адаптивно")


def delta(engine):
    g = engine.gov
    if mode(engine) == 3:
        return tr("Пауза")
    if not mode(engine):
        return state(engine)
    if g.paths.misses >= 3:
        return tr("Нет ответа")
    if g.paths.rise is None:
        return "—"
    return quantity(
        "Δ " + ("+" if round(g.paths.rise) > 0 else "") + str(round(g.paths.rise)) + " " + tr("мс")
    )


def pad_color(engine):
    night = QApplication.instance().ggDark
    if not mode(engine):
        return "pad-dim" if night else "pad"
    if engine.gov.paths.misses >= 3 or engine.gov.hold or engine.gov.paths.scale < 1:
        return "pad-warn"
    return "pad-on" if night else "pad-day"


class Badge(QToolButton):
    def __init__(self, w):
        super().__init__(w)
        self.w = w
        self.animator = QObject(self)
        self.setObjectName("gameBadge")
        self.setFocusPolicy(Qt.StrongFocus)
        self.setFixedHeight(32)
        self.clicked.connect(w.actions["diagnose"].trigger)
        self.active = None
        self.setIconSize(QSize(21, 21))

    def refresh(self):
        e = self.w.e
        m = mode(e)
        title = tr("Игровой режим")
        status = title + " · " + delta(e)
        desc = status + " · " + tr("Диагностика скорости")
        self.setAccessibleName(desc)
        self.setAccessibleDescription(tr("Контрольные узлы, не сервер матча"))
        key = pad_color(e)
        if key != getattr(self, "artwork", None):
            self.artwork = key
            self.setIcon(QIcon(art(key)))
        if self.active != m:
            self.active = m
            skin.animate(
                self.animator,
                CURVES["size"],
                lambda f: self.setIconSize(QSize(1, 1) * round(21 * f)),
            )
        compact = self.w.width() < 1020
        self.setText(delta(e) if compact else status)
        icon_only = compact and not m
        self.setToolButtonStyle(Qt.ToolButtonIconOnly if icon_only else Qt.ToolButtonTextBesideIcon)
        self.setToolTip(desc if icon_only else "")


def path_caption(paths):
    detail = ""
    if all(x is None for x in paths.last):
        detail = tr("Нет ответа" if paths.misses >= 3 else "Нет данных")
    elif paths.last[2] is None:
        detail = tr("Шлюз недоступен")
    return "  ·  ".join(filter(None, [tr("Контрольные узлы, не сервер матча"), detail]))


class PathsView(QWidget):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.setFixedHeight(136)
        self.setMinimumWidth(350)
        self.setAccessibleName(tr("Контрольные узлы, не сервер матча"))

    def paintEvent(self, event):
        g = self.owner.e.gov
        w = self.width()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rtl = self.isRightToLeft()

        def area(x, y, width, height):
            return QRectF(w - x - width if rtl else x, y, width, height)

        a = w * 0.25
        for x, title in enumerate((tr("Узел"), tr("Динамика"), tr("Задержка"), tr("Джиттер"))):
            text(p, area(a * x, 0, a, 23), title, 12, "muted", False, Qt.AlignCenter)
        desc = []
        for i, host in enumerate(path_names()):
            y = 25 + 36 * i
            color = (*directions(), skin.INK["muted"])[i]
            text(p, area(0, y, a, 34), host, 13, "body", True, Qt.AlignCenter)
            series = list(g.paths.series[i])
            if series:
                spark(p, area(a + 6, y + 5, a - 12, 23), series, color, 6)
            else:
                text(p, area(a, y, a, 34), "—", 13, "muted", False, Qt.AlignCenter)
            vals = [
                metric(n) + (" " + tr("мс") if n is not None else "")
                for n in (g.paths.last[i], g.paths.spread[i])
            ]
            for j, val in enumerate(vals):
                text(p, area((2 + j) * a, y, a, 34), val, 13, "ink", True, Qt.AlignCenter)
            desc.append(host + "   " + "   ".join(vals))
        p.end()
        self.setAccessibleDescription("\n".join(desc))
