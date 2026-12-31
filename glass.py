from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QLabel,
    QHBoxLayout,
    QToolButton,
    QMenu,
    QTreeWidgetItem,
    QSizePolicy,
    QStyle,
    QToolTip,
)
from PySide6.QtCore import Qt, QEvent, QObject, QRectF, QRect, QSize, QTimer, QSettings
from PySide6.QtGui import (
    QPainter,
    QPainterPath,
    QPixmap,
    QColor,
    QPalette,
    QAction,
    QPen,
    QLinearGradient,
)
from functools import lru_cache
import skin
from lang import tr

COLORS = "ink body muted hair canvas wash primary navy up down ready pending active pause white error secondary hover selected group surface shadow railText railAccent railSelected".split()
LIGHT = "141415 232326 4b4c51 ccccd2 fdfdfd dce9f8 295fb6 141c2c 09633e 235ab6 008d46 d2d5da 236bdb 924b05 ffffff ad2532 edeef0 e3e9ef 1669d1 e3e4e7 fdfdfd aeb0b6 131f1f 00533d b2d4cb".split()
DARK = "f5f5f7 e2e2e7 abacb4 39393e 1c1c1e 243b58 5aabff 151922 63d999 67b5ff 32d17b 404048 0a84ff ffc478 ffffff ff757a 252527 34363d 075fbf 343438 2b2b30 111113 f4f4fa 55e2ad 244f46".split()


def apply(app, dark):
    palette = dict(zip(COLORS, ["#" + c for c in (DARK if dark else LIGHT)], strict=True))
    skin.INK.update(palette)
    skin.BLUE = palette["primary"]
    skin.GREEN = palette["up"]
    pal = app.palette()
    for role, k in [
        (QPalette.Window, "canvas"),
        (QPalette.WindowText, "ink"),
        (QPalette.Base, "canvas"),
        (QPalette.Text, "ink"),
        (QPalette.Button, "surface"),
        (QPalette.ButtonText, "ink"),
        (QPalette.Highlight, "selected"),
        (QPalette.HighlightedText, "white"),
        (QPalette.PlaceholderText, "muted"),
    ]:
        pal.setColor(role, QColor(palette[k]))
    app.setPalette(pal)
    qss = (skin.ROOT / "style.qss").read_text("utf8").replace("@/", skin.ROOT.as_posix() + "/")
    for k in sorted(palette, key=len, reverse=True):
        qss = qss.replace("$" + k, palette[k])
    if dark:
        qss = qss.replace("/icons/chevron.svg", "/icons/chevron-night.svg").replace(
            "/icons/higher.svg", "/icons/higher-night.svg"
        )
    app.setStyleSheet(
        qss.replace("%scroll", "#606064" if dark else palette["shadow"])
        .replace("%glass", "rgba(255,255,255,23)" if dark else "rgba(255,255,255,165)")
        .replace("%veil", "rgba(255,255,255,22)" if dark else "rgba(30,40,60,14)")
    )
    app.ggDark = dark


@lru_cache(maxsize=24)
def tile(key):
    return skin.QIcon(str(skin.ROOT / ("tile-" + key + ".png")))


class RailSurface(QWidget):
    def __init__(self):
        super().__init__()
        self.back = [QPixmap(str(skin.ROOT / n)) for n in ("harbor.png", "harbor-night.png")]

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()), 20, 20)
        p.setClipPath(path)
        dark = QApplication.instance().ggDark
        p.drawPixmap(self.rect(), self.back[int(dark)])
        if not dark:
            wash = QLinearGradient(0, 0, 0, self.height())
            for y, rgb in (
                (0, "#bf9fae"),
                (0.17, "#b59fae"),
                (0.47, "#cac1c0"),
                (0.6, "#cac1c0"),
                (1, "#bda3ae"),
            ):
                tint = QColor(rgb)
                tint.setAlpha(51)
                wash.setColorAt(y, tint)
            p.fillRect(self.rect(), wash)
        p.end()


class Options:
    def __init__(self, ui):
        w = ui.w
        self.ui = ui
        self.button = QToolButton()
        self.button.setAccessibleName(tr("Меню приложения"))
        self.button.setToolTip(
            tr("Меню приложения") + "   F10\n" + tr("Тёмная тема") + "   Ctrl+Shift+D"
        )
        self.button.setObjectName("more")
        self.button.setIconSize(QSize(20, 20))
        self.button.setFixedSize(38, 38)
        self.button.setPopupMode(QToolButton.InstantPopup)
        self.menu = QMenu(w)
        self.button.setMenu(self.menu)
        w.menuBar().hide()
        for a in w.menuBar().actions():
            self.menu.addAction(a)
        for a in w.actions.values():
            w.addAction(a)
        self.menu.addSeparator()
        self.appearance = self.menu.addAction("Тёмная тема")
        self.appearance.setCheckable(True)
        self.appearance.setChecked(QApplication.instance().ggDark)
        self.appearance.setShortcut("Ctrl+Shift+D")
        w.addAction(self.appearance)
        self.appearance.toggled.connect(self.toggle)
        self.classic = self.menu.addAction("Показывать строку меню")
        self.classic.setCheckable(True)
        self.classic.toggled.connect(w.menuBar().setVisible)
        self.key = QAction("Меню приложения", w)
        self.key.setShortcut("F10")
        self.key.triggered.connect(self.button.showMenu)
        w.addAction(self.key)

    def toggle(self, checked):
        app = QApplication.instance()
        apply(app, checked)
        self.refresh()
        self.ui.w.sidebar.viewport().update()
        self.ui.w.table.viewport().update()
        self.ui.railPanel.update()
        self.ui.resize()
        if app.platformName() != "offscreen":
            QSettings("GGTorrent", "Studio4").setValue("dark", checked)

    def refresh(self):
        ui = self.ui
        w = ui.w
        ink = skin.INK
        self.button.setIcon(skin.icon("more", ink["body"]))
        self.appearance.setIcon(skin.icon("theme", ink["body"]))
        self.classic.setIcon(skin.icon("show", ink["body"]))
        for key, a in w.actions.items():
            a.setIcon(
                skin.icon(
                    {
                        "locations": "open",
                        "rss": "network",
                        "updates": "announce",
                        "windows": "show",
                        "about": "info",
                        "phone": "network",
                        "force_start": "go",
                        "halt": "stop",
                        "halt_all": "stop",
                    }.get(key, key),
                    ink["error"] if key in ("remove", "halt", "halt_all") else ink["body"],
                )
            )
        for k, b in ui.tools.items():
            b.setIcon(
                skin.icon(
                    k,
                    ink["white"] if k == "file" else ink["error"] if k == "remove" else ink["body"],
                )
            )
        for key, b in ui.shortcuts.items():
            b.setIcon(skin.icon(key, ink["railAccent"]))
        for key, b in [("periods", w.stats.periods), ("diagnose", w.graph.diagnose)]:
            b.setIcon(skin.icon(key, ink["primary"]))
        for j, key in enumerate(ui.tabKeys):
            w.tabs.setTabIcon(j, skin.icon(key, ink["body"]))
        for i, (l, box, val) in enumerate(ui.meters):
            col = ink["up" if i else "primary"]
            l.setPixmap(skin.icon("up" if i else "down", col).pixmap(19, 19))
            skin.tint(val, ink["ink"])
        w.log.refresh_theme()
        ins = ui.inspector
        ins.u.folder.setIcon(skin.icon("open", ink["body"]))
        ins.restore_copy()
        ins.change_view()
        ins.fields.rehighlight()


@lru_cache(maxsize=3)
def light_button(name):
    stops = {
        "jade": ("#008d62", "#007f57", "#016d4e", "#006248"),
        "mint": ("#009e72", "#008f66", "#007d5a", "#006e50"),
        "pine": ("#006f50", "#006448", "#00593e", "#004f37"),
    }
    face = QPixmap(str(skin.ROOT / (name + ".png")))
    gradient = QLinearGradient(0, 0, 0, face.height())
    for y, c in zip((0, 0.20, 0.70, 1), stops[name]):
        gradient.setColorAt(y, QColor(c))
    p = QPainter(face)
    p.setCompositionMode(QPainter.CompositionMode_SourceAtop)
    p.fillRect(face.rect(), gradient)
    p.end()
    return face


class AddButton(QToolButton):
    def __init__(self, parent):
        super().__init__(parent)
        self.art = [QPixmap(str(skin.ROOT / (n + ".png"))) for n in ("jade", "mint", "pine")]

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        state = 2 if self.isDown() else int(self.underMouse())
        img = (
            self.art[state]
            if QApplication.instance().ggDark
            else light_button(("jade", "mint", "pine")[state])
        )
        h = self.height()
        w = self.width()
        left = min(w // 2, h // 2)
        p.drawPixmap(QRect(0, 0, left, h), img, QRect(0, 0, 40, 80))
        p.drawPixmap(QRect(left, 0, w - 2 * left, h), img, QRect(40, 0, 160, 80))
        p.drawPixmap(QRect(w - left, 0, left, h), img, QRect(200, 0, 40, 80))
        f = self.font()
        f.setWeight(skin.QFont.DemiBold)
        p.setFont(f)
        text = tr("Добавить") if self.toolButtonStyle() == Qt.ToolButtonTextBesideIcon else ""
        tw = p.fontMetrics().horizontalAdvance(text)
        start = (w - 20 - (tw + 4 if text else 0)) // 2
        rtl = self.isRightToLeft() and text
        self.icon().paint(p, QRect(w - start - 20 if rtl else start, (h - 20) // 2, 20, 20))
        p.setPen(QColor("white"))
        if text:
            p.drawText(
                QRect(start if rtl else start + 24, 0, tw + 3, h),
                Qt.AlignVCenter | Qt.AlignLeft,
                text,
            )
        if self.hasFocus() and self.property("keyFocus"):
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor("#afffffff"), 1.4))
            p.drawRoundedRect(self.rect().adjusted(3, 3, -3, -3), h / 2 - 3, h / 2 - 3)
        p.end()


class Hint(QWidget):
    def __init__(self, ui, key, b):
        super().__init__()
        self.b, self.ui, self.key = b, ui, key
        self.setObjectName("hintHost")
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(b)
        b.setFocusPolicy(Qt.StrongFocus)
        b.installEventFilter(self)
        self.sync()

    def sync(self):
        k, b, w = self.key, self.b, self.ui.w
        self.setFocusPolicy(Qt.NoFocus if b.isEnabled() else Qt.StrongFocus)
        if k == "more":
            self.setToolTip(b.toolTip())
            b.setAccessibleDescription(b.toolTip())
            return
        a = w.actions[k]
        title = a.text().replace("&", "")
        if k in ("up", "down"):
            title += " · " + tr("Очередь")
        key = a.shortcut().toString()
        lines = [title + ("   " + key if key else "")]
        if k == "quiet":
            from activity import speed

            c = w.e.c
            state = "Включён вручную" if c["alt"] else "По расписанию" if w.e.alt else "Выключен"
            limits = [speed(c["alt_" + d] * 1024) if c["alt_" + d] else "∞" for d in ("down", "up")]
            lines = [
                tr("Тихий режим — временные лимиты скорости"),
                tr(state) + "   ·   ↓ " + limits[0] + "   ↑ " + limits[1],
                "Ctrl+L   ·   " + tr("Ручное переключение"),
            ]
        if k in ("resume", "pause"):
            lines.append(
                tr("Правая кнопка —")
                + " "
                + w.actions["force_start" if k == "resume" else "halt"].text()
            )
        if not b.isEnabled():
            lines.append(
                tr("Выберите одну задачу" if k in ("choose", "properties") else "Выберите задачу")
            )
        tip = "\n".join(lines)
        description = tip
        if b.toolButtonStyle() != Qt.ToolButtonIconOnly:
            tip = ""
        changed = self.toolTip() != tip
        for obj in (b, self):
            obj.setToolTip(tip)
            obj.setAccessibleName(title)
            obj.setAccessibleDescription(description)
        if (
            tip
            and changed
            and (b.hasFocus() or self.hasFocus() or b.underMouse())
            and QToolTip.isVisible()
        ):
            QToolTip.showText(self.mapToGlobal(self.rect().bottomLeft()), tip, self)

    def show_hint(self):
        self.sync()
        if self.toolTip():
            QToolTip.showText(self.mapToGlobal(self.rect().bottomLeft()), self.toolTip(), self)

    def eventFilter(self, obj, ev):
        t = ev.type()
        if t == QEvent.EnabledChange:
            self.sync()
        elif t == QEvent.ToolTip:
            self.show_hint()
            return True
        elif t == QEvent.FocusIn and ev.reason() in (
            Qt.TabFocusReason,
            Qt.BacktabFocusReason,
            Qt.ShortcutFocusReason,
            Qt.OtherFocusReason,
        ):
            self.show_hint()
        elif t == QEvent.FocusOut:
            QToolTip.hideText()
        return False

    def focusInEvent(self, ev):
        self.show_hint()
        super().focusInEvent(ev)

    def focusOutEvent(self, ev):
        QToolTip.hideText()
        super().focusOutEvent(ev)


def controls(ui):
    w = ui.w
    bar = w.bar
    w.removeToolBar(bar)
    bar.clear()
    bar.setParent(ui.right)
    bar.setFloatable(False)
    bar.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
    ui.tools = {}
    ui.groups = []
    ui.hints = {}
    ui.shortcuts = {}
    ui.rail.insertSpacing(ui.rail.count() - 1, 9)
    for key, label in (("past", "История"), ("catalog", "Каталог")):
        b = QToolButton()
        b.setObjectName("libraryLink")
        b.setText(tr(label))
        b.setAccessibleName(w.actions[key].text())
        b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        b.setFocusPolicy(Qt.StrongFocus)
        b.setIconSize(QSize(19, 19))
        b.clicked.connect(w.actions[key].trigger)
        ui.shortcuts[key] = b
        ui.rail.insertWidget(ui.rail.count() - 1, b)
    for group in [
        ("file",),
        ("magnet",),
        ("resume", "pause", "remove"),
        ("up", "down"),
        ("choose", "properties", "open"),
        ("quiet", "settings"),
    ]:
        tray = QWidget()
        tray.setObjectName("cluster" if "file" not in group else "call")
        row = QHBoxLayout(tray)
        row.setSpacing(0)
        row.setContentsMargins(2, 2, 2, 2)
        for k in group:
            a = w.actions[k]
            b = AddButton(tray) if k == "file" else QToolButton(tray)
            if k in ("file", "magnet"):
                a.setText(tr("Добавить торрент" if k == "file" else "Добавить Magnet"))
                a.setIconText(tr("Добавить") if k == "file" else "Magnet")
            b.setDefaultAction(a)
            if k == "file":
                b.setObjectName("add")
                b.setText(tr("Добавить"))
            elif k == "magnet":
                b.setText("Magnet")
            host = ui.hints[k] = Hint(ui, k, b)
            row.addWidget(host)
            ui.tools[k] = b
        bar.addWidget(tray)
        ui.groups.append(tray)
    bar.setVisible(True)
    ui.options = Options(ui)
    ui.hints["more"] = Hint(ui, "more", ui.options.button)
    ui.options.refresh()


class Segment(QObject):
    def __init__(self, bar):
        super().__init__(bar)
        self.bar = bar
        self.prev = 0
        self.box = None
        bar.setMouseTracking(True)
        bar.installEventFilter(self)

    def change(self, index):
        start = QRectF(self.box or self.bar.tabRect(self.prev))
        end = QRectF(self.bar.tabRect(index))
        self.prev = index

        def step(f):
            if f == 1:
                self.box = None
            else:
                self.box = QRectF(
                    start.x() + (end.x() - start.x()) * f,
                    end.y(),
                    start.width() + (end.width() - start.width()) * f,
                    end.height(),
                )
            self.bar.update()

        skin.animate(self, skin.MOTION["glide"], step)

    def eventFilter(self, obj, ev):
        if ev.type() != QEvent.Paint:
            return False
        p = QPainter(obj)
        p.setRenderHint(QPainter.Antialiasing)
        ink = skin.INK
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(ink["group"]))
        p.drawRoundedRect(obj.rect(), 18, 18)
        chosen = obj.currentIndex()
        if chosen < 0:
            p.end()
            return True
        r = QRectF(self.box or obj.tabRect(chosen)).adjusted(3, 3, -3, -3)
        p.setBrush(QColor(ink["shadow"]))
        p.drawRoundedRect(r.translated(0, 1.3), r.height() / 2, r.height() / 2)
        p.setBrush(QColor(ink["canvas"] if not QApplication.instance().ggDark else "#58585f"))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        for i in range(obj.count()):
            a = obj.tabRect(i)
            txt = obj.tabText(i)
            f = obj.font()
            f.setPixelSize(13)
            f.setWeight(skin.QFont.DemiBold if i == chosen else skin.QFont.Normal)
            p.setFont(f)
            p.setPen(QColor(ink["ink"] if i == chosen else ink["body"]))
            if txt:
                p.drawText(a, Qt.AlignCenter, txt)
            else:
                obj.tabIcon(i).paint(
                    p, a.adjusted(0, 3, 0, -3).center().x() - 10, a.center().y() - 9, 20, 20
                )
        if obj.hasFocus() and obj.property("keyFocus"):
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(ink["primary"]), 1.5))
            p.drawRoundedRect(r, 15, 15)
        p.end()
        return True
