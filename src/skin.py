from lang import tr

from pathlib import Path
import json, os, re, time
from functools import lru_cache
from PySide6.QtCore import Qt, QObject, QEvent, QTimer, QSize, QRect, QRectF, QPointF
from PySide6.QtGui import (
    QIcon,
    QPainter,
    QPixmap,
    QColor,
    QFont,
    QPen,
    QLinearGradient,
    QPainterPath,
    QPalette,
)
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QLabel,
    QHBoxLayout,
    QVBoxLayout,
    QPushButton,
    QToolButton,
    QLineEdit,
    QStyledItemDelegate,
    QStyle,
    QSizePolicy,
    QHeaderView,
    QMessageBox,
    QDialogButtonBox,
    QInputDialog,
    QCheckBox,
    QTabBar,
    QComboBox,
    QAbstractSpinBox,
    QPlainTextEdit,
    QTreeWidget,
)
from PySide6.QtSvg import QSvgRenderer
import ctypes, glass
from PySide6.QtWidgets import QTreeWidgetItem, QBoxLayout

ROOT = Path(__file__).with_name("assets")
MOTION = json.loads((ROOT / "motion.json").read_text())
INK = json.loads((ROOT / "ink.json").read_text())
GREEN = INK["up"]
BLUE = INK["primary"]
STATUS = "all receive send check active inactive pause queue noseed clock doc choose search warn disk offline".split()
PREFS = "properties show open network speed magnet track queue clock disk settings".split()
BUTTONS = {
    "Отмена": "clear",
    "Cancel": "clear",
    "Применить": "ok",
    "ОК": "ok",
    "OK": "ok",
    "Обзор…": "open",
    "…": "open",
    "Сбросить раздел": "reset",
    "Выбрать всё": "choose",
    "Снять выбор": "box",
    "Развернуть всё": "expand",
    "Свернуть всё": "collapse",
    "Подтвердить выбор": "ok",
    "Применить выбор": "ok",
    "Пропустить": "noseed",
    "Низкий": "down",
    "Обычный": "normal",
    "Высокий": "up",
    "Добавить": "file",
    "Убрать": "minus",
    "Обновить": "announce",
    "Да": "ok",
    "Нет": "clear",
    "Yes": "ok",
    "No": "clear",
    "Добавить торрент": "file",
    "Сбросить фильтры": "reset",
}


def enabled():
    if os.environ.get("GG_REDUCE_MOTION") == "1":
        return False
    state = ctypes.c_int(1)
    if os.name == "nt":
        ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(state), 0)
    return bool(state.value)


@lru_cache(maxsize=240)
def icon(key, color="#243B42"):
    raw = (ROOT / "icons" / (key + ".svg")).read_bytes().replace(b"#243B42", color.encode())
    render = QSvgRenderer(raw)
    pm = QPixmap(72, 72)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    render.render(p)
    p.end()
    ico = QIcon(pm)
    ico.addPixmap(pm, QIcon.Selected)
    return ico


def file_icon(name):
    n = name.casefold()
    if n == "magnet":
        return glass.tile("magnet")
    for k, color, extensions in [
        ("cube", "#7651dd", (".blend", ".stl", ".obj", ".fbx", ".glb", " • 3d")),
        ("photo", "#d67219", (".svg", ".png", ".jpg", ".webp", ".psd", ".ai", " • иконки")),
        ("movie", "#e24e79", (".mkv", ".mov", ".avi", ".mp4", ".webm", ".aep", " • движение")),
        ("audio", "#009988", (".mp3", ".aac", ".ogg", ".wav", ".flac")),
        ("code", "#3762e7", (".py", ".json", ".html", ".js", ".css", ".exe", ".msi")),
        ("doc", "#587398", (".pdf", ".doc", ".txt", ".docx", ".epub")),
        ("disk", "#2480be", (".img", ".iso")),
    ]:
        if n.endswith(extensions):
            return glass.tile(k)
    return glass.tile("packageFile")


def label(text, name="", parent=None):
    v = QLabel(text, parent)
    v.setObjectName(name)
    return v


def tint(l, color):
    style = "color:" + color
    if l.styleSheet() != style:
        l.setStyleSheet(style)


def animate(obj, seq, fn):
    old = getattr(obj, "_motion", None)
    if old is not None:
        old.stop()
        old.deleteLater()
        obj._motion = None
    if not enabled():
        fn(seq[-1])
        return
    start = time.monotonic()
    t = obj._motion = QTimer(obj)
    t.setTimerType(Qt.PreciseTimer)

    def step():
        i = min(len(seq) - 1, int((time.monotonic() - start) * 60))
        fn(seq[i])
        if i >= len(seq) - 1:
            t.stop()

    t.timeout.connect(step)
    t.start(16)
    step()


class Events(QObject):
    def eventFilter(self, obj, ev):
        typ = ev.type()
        if typ in (QEvent.FocusIn, QEvent.MouseButtonPress, QEvent.KeyPress) and isinstance(
            obj,
            (
                QPushButton,
                QToolButton,
                QTabBar,
                QCheckBox,
                QComboBox,
                QLineEdit,
                QAbstractSpinBox,
                QPlainTextEdit,
                QTreeWidget,
            ),
        ):
            keyboard = typ == QEvent.KeyPress or (
                typ == QEvent.FocusIn
                and ev.reason()
                in (Qt.TabFocusReason, Qt.BacktabFocusReason, Qt.ShortcutFocusReason)
            )
            if bool(obj.property("keyFocus")) != keyboard:
                obj.setProperty("keyFocus", keyboard)
                if not isinstance(obj, QTabBar):
                    obj.style().unpolish(obj)
                    obj.style().polish(obj)
                obj.update()
        if (
            typ == QEvent.ToolTip
            and isinstance(obj, QToolButton)
            and obj.text()
            and (obj.toolButtonStyle() != Qt.ToolButtonIconOnly or obj.icon().isNull())
        ):
            return True
        if (
            typ == QEvent.Show
            and isinstance(obj, (QPushButton, QToolButton))
            and not isinstance(obj.parentWidget(), (QLineEdit, QTabBar))
        ):
            from feedback import tint_button

            tint_button(obj)
        if typ == QEvent.Show and isinstance(obj, QPushButton) and obj.icon().isNull():
            txt = obj.text().replace("&", "")
            k = BUTTONS.get(txt)
            if k:
                primary = txt in (
                    "Применить",
                    "ОК",
                    "OK",
                    "Подтвердить выбор",
                    "Применить выбор",
                    "Добавить торрент",
                )
                obj.setProperty("accent", primary)
                obj.setIcon(icon(k, "#ffffff" if primary else "#3e5176"))
                obj.setIconSize(QSize(16, 16))
                obj.style().unpolish(obj)
                obj.style().polish(obj)
        if (
            typ
            in (
                QEvent.Enter,
                QEvent.Leave,
                QEvent.MouseButtonPress,
                QEvent.MouseButtonRelease,
                QEvent.KeyPress,
                QEvent.KeyRelease,
                QEvent.Hide,
                QEvent.EnabledChange,
                QEvent.WindowDeactivate,
            )
            and isinstance(obj, (QPushButton, QToolButton))
            and not isinstance(obj.parentWidget(), (QLineEdit, QTabBar))
        ):
            from feedback import play

            play(obj, ev)
        return False


def install(app):
    if hasattr(app, "ggSkin"):
        return
    app.setStyle("Fusion")
    logo = QIcon(str(ROOT / "drive.ico"))
    logo.addFile(str(ROOT / "drive.png"), QSize(512, 512))
    app.setWindowIcon(logo)
    dark = (
        glass.QSettings("GGTorrent", "Studio4").value("dark", False, type=bool)
        if app.platformName() != "offscreen"
        else False
    )
    glass.apply(app, dark)
    app.ggSkin = Events(app)
    app.installEventFilter(app.ggSkin)


def searchBox(e):
    e.addAction(icon("search", "#6d7f9d"), QLineEdit.LeadingPosition)
    e.setMinimumWidth(128)
    for tool in e.findChildren(QToolButton):
        if tool.defaultAction() and tool.defaultAction().objectName() == "_q_qlineeditclearaction":
            tool.setIcon(icon("clear"))


def prefs(d):
    searchBox(d.search)
    d.nav.setIconSize(QSize(19, 19))
    d.nav.setFixedWidth(202)
    for i, k in enumerate(PREFS):
        nav_icon = QIcon(icon(k, BLUE))
        nav_icon.addPixmap(icon(k, "#ffffff").pixmap(32, 32), QIcon.Selected)
        d.nav.item(i).setIcon(nav_icon)
    d.resize(950, 680)
    d.layout().setContentsMargins(17, 17, 17, 17)
    d.layout().setSpacing(13)


def prefs_page(page):
    page.layout().setContentsMargins(22, 18, 22, 18)
    page.layout().itemAt(0).widget().setObjectName("sectionTitle")
    page.layout().itemAt(1).widget().setObjectName("sub")


def drawIcon(p, key, x, y, color, size=17):
    icon(key, color).paint(p, QRect(x, y, size, size))


class Rail(QStyledItemDelegate):
    def sizeHint(self, o, i):
        return QSize(186, 37)

    def paint(self, p, o, i):
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        r = o.rect.adjusted(0, 1, -1, -1)
        key = i.data(Qt.UserRole)
        sel = bool(o.state & QStyle.State_Selected)
        hot = bool(o.state & QStyle.State_MouseOver)
        rtl = o.direction == Qt.RightToLeft

        def visual(rect):
            return QStyle.visualRect(o.direction, r, rect)

        align = Qt.AlignVCenter | (Qt.AlignRight if rtl else Qt.AlignLeft)
        fg = INK["railText"]
        if sel or hot:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(INK["railSelected"] if sel else "#158090a6"))
            p.drawRoundedRect(r, 11, 11)
        text = i.data() or ""
        f = QFont("Segoe UI")
        f.setPixelSize(14)
        if i.data(Qt.UserRole + 2):
            f.setPixelSize(13)
            f.setWeight(QFont.DemiBold)
            p.setFont(f)
            p.setPen(QColor(INK["muted"]))
            p.drawText(visual(r.adjusted(11, 0, -25, 0)), align, text)
            drawIcon(
                p,
                "chevron" if i.data(Qt.UserRole + 3) else "right",
                r.x() + 9 if rtl else r.right() - 24,
                r.center().y() - 7,
                INK["muted"],
                15,
            )
        elif key:
            k = (
                STATUS[int(i.data(Qt.UserRole + 4) or 0)]
                if key[0] == "status"
                else {"Папки": "open", "Метки": "tag", "Трекеры": "track", "Категории": "category"}[
                    key[0]
                ]
            )
            color = (
                INK["error"]
                if k in ("warn", "offline", "disk") and not text.endswith("  (0)")
                else INK["railAccent"]
            )
            drawIcon(p, k, r.right() - 30 if rtl else r.x() + 10, r.center().y() - 9, color, 20)
            if sel:
                f.setWeight(QFont.DemiBold)
            p.setFont(f)
            f.setPixelSize(12)
            p.setFont(f)
            title, _, count = text.rpartition("  (")
            count = count.rstrip(")")
            w = max(23, p.fontMetrics().horizontalAdvance(count) + 11)
            b = r.adjusted(r.width() - w - 6, 5, -6, -5)
            if count and count != "0":
                p.setPen(QColor(INK["muted"]))
                p.drawText(visual(b), Qt.AlignCenter, count)
            f.setPixelSize(14)
            p.setFont(f)
            rr = r.adjusted(38, 0, -w - 11, 0)
            p.setPen(QColor(fg))
            p.drawText(
                visual(rr),
                align,
                p.fontMetrics().elidedText(title or text, Qt.ElideRight, rr.width()),
            )
        else:
            f.setPixelSize(13)
            f.setWeight(QFont.DemiBold)
            p.setFont(f)
            p.setPen(QColor(INK["muted"]))
            p.drawText(visual(r.adjusted(10, 0, -26, 0)), align, text)
            if i.model().rowCount(i):
                drawIcon(
                    p,
                    "chevron" if o.widget.isExpanded(i) else "right",
                    r.x() + 9 if rtl else r.right() - 23,
                    r.center().y() - 7,
                    INK["muted"],
                    14,
                )
        p.restore()


class Cells(QStyledItemDelegate):
    def paint(self, p, o, i):
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        r = o.rect
        sel = bool(o.state & QStyle.State_Selected)
        hot = bool(o.state & QStyle.State_MouseOver)
        fg = INK["white"] if sel else INK["ink"]
        secondary = INK["white"] if sel else INK["muted"]
        if sel or hot:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(INK["selected"] if sel else INK["hover"]))
            p.setClipRect(r)
            p.drawRoundedRect(
                QRectF(0, r.top() + 1, o.widget.viewport().width(), r.height() - 2), 10, 10
            )
        text = i.data() or ""
        text = str(text)
        col = i.column()
        rtl = o.direction == Qt.RightToLeft

        def leading(size):
            return r.right() - size + 1 if rtl else r.left()

        def indent(size):
            r.adjust(0, 0, -size, 0) if rtl else r.adjust(size, 0, 0, 0)

        r = r.adjusted(7, 0, -5, 0)
        f = o.font
        if col == 1:
            ico = i.data(Qt.DecorationRole)
            if ico:
                ico.paint(p, QRect(leading(30), r.center().y() - 15, 30, 30))
                indent(37)
            f.setWeight(QFont.DemiBold)
        elif col == 2:
            color = {
                tr(k): v
                for k, v in (
                    ("Раздача", "ready"),
                    ("Готово", "ready"),
                    ("Загрузка", "active"),
                    ("Ошибка", "error"),
                    ("Пауза", "pause"),
                )
            }.get(text.removesuffix(" ⚡"), "muted")
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(INK["white"] if sel else INK[color]))
            p.drawEllipse(leading(7), r.center().y() - 3, 7, 7)
            indent(14)
        elif col == 5:
            v = float(i.data(Qt.UserRole + 1) or 0)
            if v >= 1:
                drawIcon(
                    p,
                    "check",
                    leading(17),
                    r.center().y() - 8,
                    INK["white"] if sel else INK["up"],
                    17,
                )
                indent(22)
            else:
                bar = QRectF(r.x(), r.center().y() + 9, max(0, r.width() - 6), 4)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#60ffffff" if sel else INK["hair"]))
                p.drawRoundedRect(bar, 2, 2)
                bar.setWidth(bar.width() * max(0, min(1, v)))
                p.setBrush(QColor(INK["white"] if sel else INK["active"]))
                p.drawRoundedRect(bar, 2, 2)
                r.adjust(0, 0, 0, -10)
            text = text.replace(".0%", " %").replace(".", ",")
        elif col == 0 or text == "—":
            fg = secondary
        p.setFont(f)
        p.setPen(QColor(fg))
        p.drawText(
            r,
            Qt.AlignVCenter | (Qt.AlignRight if rtl else Qt.AlignLeft),
            p.fontMetrics().elidedText(text, Qt.ElideRight, max(0, r.width())),
        )
        p.restore()


class Empty(QWidget):
    def __init__(self, w):
        super().__init__(w.table.viewport())
        self.w = w
        self.setObjectName("empty")
        self.hide()
        self.setAcceptDrops(False)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        self.art = label("")
        self.art.setAlignment(Qt.AlignCenter)
        self.title = label("", "emptyTitle")
        self.sub = label("", "muted")
        self.ctl = QPushButton("Добавить торрент")
        self.ctl.clicked.connect(self.open)
        for obj in [self.art, self.title, self.sub, self.ctl]:
            v.addWidget(obj, 0, Qt.AlignCenter)
        self.logo = QPixmap(str(ROOT / "drive.png"))
        self.scale = 1.0
        self.mode = None
        self.parentWidget().installEventFilter(self)

    def open(self):
        if self.mode:
            self.w.search.clear()
            self.w.sidebar.setCurrentItem(self.w.sidebar.topLevelItem(0))
        else:
            self.w.actions["file"].trigger()

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Resize:
            self.place()
        return False

    def place(self):
        box = self.parentWidget().rect()
        self.art.setVisible(box.height() >= 190)
        self.art.setFixedHeight(min(128, max(75, box.height() - 116)))
        self.sub.setVisible(box.height() >= 112)
        self.title.setVisible(box.height() >= 86)
        height = min(243 if box.height() >= 190 else 117, box.height())
        self.setGeometry((box.width() - 402) // 2, (box.height() - height) // 2, 402, height)
        self.frame(self.scale)

    def frame(self, scale):
        self.scale = scale
        side = round(self.art.height() * 0.9 * scale * self.devicePixelRatioF())
        img = self.logo.scaled(side, side, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        img.setDevicePixelRatio(self.devicePixelRatioF())
        self.art.setPixmap(img)

    def showEvent(self, ev):
        self.place()
        animate(self, MOTION["receive"], self.frame)

    def refresh(self, empty, filtered):
        if not empty:
            self.hide()
            return
        if self.mode != filtered:
            animate(self.ctl, [1], lambda v: None)
            self.mode = filtered
            self.title.setText(tr("Ничего не найдено" if filtered else "Добавьте первый торрент"))
            self.sub.setText(
                tr(
                    "Попробуйте другой запрос или раздел"
                    if filtered
                    else "Перетащите файл .torrent сюда или вставьте magnet-ссылку"
                )
            )
            self.ctl.setText(tr("Сбросить фильтры" if filtered else "Добавить торрент"))
            self.ctl.setIcon(icon("reset" if filtered else "file", "#ffffff"))
            self.ctl.setProperty("accent", True)
            self.ctl.setIconSize(QSize(20, 20))
        if self.isHidden():
            self.place()
            self.show()


class Workspace(QObject):
    def __init__(self, w, split, top):
        super().__init__(w)
        self.w = w
        self.split = split
        w.resize(1460, 892)
        w.setWindowIcon(QApplication.windowIcon())
        w.tray.setIcon(w.windowIcon())
        base = w.centralWidget()
        base.setObjectName("base")
        lay = base.layout()
        lay.setContentsMargins(10, 9, 20, 2)
        lay.removeItem(top)
        right = QWidget()
        self.right = right
        right.setMinimumWidth(532)
        w.outer.replaceWidget(1, right)
        v = QVBoxLayout(right)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(3)
        self.titleBox = QHBoxLayout()
        self.titleBox.setContentsMargins(0, 0, 0, 0)
        self.header = QBoxLayout(QBoxLayout.LeftToRight)
        self.header.setContentsMargins(1, 8, 1, 7)
        self.header.setSpacing(10)
        self.header.addLayout(self.titleBox, 1)
        self.header.addLayout(top)
        self.headerTop = top
        top.setSpacing(8)
        v.addLayout(self.header)
        v.addWidget(split, 1)
        split.setHandleWidth(21)
        w.outer.setHandleWidth(20)
        self.railPanel = glass.RailSurface()
        self.railPanel.setObjectName("railPanel")
        w.outer.replaceWidget(0, self.railPanel)
        rail = QVBoxLayout(self.railPanel)
        rail.setContentsMargins(11, 0, 11, 12)
        rail.setSpacing(0)
        self.brand = QWidget()
        self.brand.setObjectName("barTitle")
        brand = QHBoxLayout(self.brand)
        brand.setSpacing(11)
        brand.setContentsMargins(5, 14, 6, 14)
        pic = label("")
        pic.setPixmap(w.windowIcon().pixmap(35, 35))
        brand.addWidget(pic)
        brand.addWidget(label("GGTorrent", "brand"))
        brand.addStretch()
        rail.addWidget(self.brand)
        self.rail = rail
        rail.addWidget(w.search)
        rail.addSpacing(13)
        rail.addWidget(w.sidebar, 1)
        self.filterToggle = QTreeWidgetItem([tr("Другие фильтры")])
        self.filterToggle.setData(0, Qt.UserRole + 2, True)
        self.filterToggle.setFlags(self.filterToggle.flags() & ~Qt.ItemIsSelectable)
        self.extraFilters = []
        for i, k in enumerate(STATUS):
            item = w.sidebar.topLevelItem(i)
            item.setData(0, Qt.UserRole + 4, i)
            if i >= 8 and i != 9:
                self.extraFilters.append(item)
        w.sidebar.insertTopLevelItem(8, w.sidebar.takeTopLevelItem(9))
        w.sidebar.insertTopLevelItem(9, self.filterToggle)
        self.unfolded = False
        self.fold_filters()
        self.railRates = QHBoxLayout()
        self.railRates.setContentsMargins(8, 9, 2, 4)
        self.railRates.setSpacing(5)
        rail.addLayout(self.railRates)
        w.outer.setStretchFactor(0, 0)
        w.outer.setStretchFactor(1, 1)
        w.outer.setSizes([244, 1166])
        split.setSizes([410, 254])
        w.sidebar.setMinimumWidth(207)
        w.sidebar.setObjectName("rail")
        w.sidebar.setIndentation(10)
        w.sidebar.setRootIsDecorated(False)
        w.sidebar.setMouseTracking(True)
        w.sidebar.setItemDelegate(Rail(w.sidebar))
        w.sidebar.itemClicked.connect(self.group_clicked)
        self.railViewport = w.sidebar.viewport()
        self.railViewport.installEventFilter(self)
        w.sidebar.installEventFilter(self)
        w.sidebar.setExpandsOnDoubleClick(False)
        self.head = label("Все торренты", "h")
        self.head.setMinimumWidth(55)
        self.head.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.count = label("0", "counter")
        self.count.setFixedHeight(23)
        self.count.setAlignment(Qt.AlignCenter)
        self.titleBox.addWidget(self.head)
        self.titleBox.addWidget(self.count)
        self.titleBox.addStretch()
        searchBox(w.search)
        w.search.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        w.search.setPlaceholderText("Поиск")
        self.meters = []
        for title, name, color in [("Приём", "down", BLUE), ("Отдача", "up", GREEN)]:
            sym = label("")
            sym.setPixmap(icon(name, color).pixmap(19, 19))
            self.railRates.addWidget(sym)
            stack = QVBoxLayout()
            stack.setSpacing(0)
            stack.addWidget(label(title, "rateLabel"))
            val = label("", "rate")
            val.setMinimumWidth(65)
            tint(val, color)
            stack.addWidget(val)
            self.railRates.addLayout(stack, 1)
            self.meters.append((sym, stack, val))
        w.table.setObjectName("tasks")
        w.table.setItemDelegate(Cells(w.table))
        w.table.setMouseTracking(True)
        w.table.setIconSize(QSize(22, 22))
        widths = [39, 302, 122, 72, 72, 106, 100, 93, 93, 86]
        for j, width in enumerate(widths):
            w.table.setColumnWidth(j, width)
        w.table.header().moveSection(5, 3)
        w.table.header().moveSection(6, 4)
        w.table.header().moveSection(7, 5)
        w.table.header().moveSection(8, 6)
        w.table.headerItem().setText(7, "Приём")
        w.table.headerItem().setText(8, "Отдача")
        w.table.header().setToolTip(
            "Сиды и пиры — подключено (известно). Столбцы можно перетаскивать."
        )
        for j in (7, 8):
            w.columns.actions()[j - 1].setText(w.table.headerItem().text(j))
        self.empty = Empty(w)
        w.tabs.setIconSize(QSize(18, 18))
        for i, k in enumerate(["info", "open", "peers", "track", "graph", "doc", "stats"]):
            w.tabs.setTabIcon(i, icon(k, INK["body"]))
        w.tabs.setUsesScrollButtons(True)
        w.tabs.tabBar().setExpanding(False)
        self.infoPage = QWidget()
        self.infoPage.setObjectName("bottom")
        w.tabs.removeTab(0)
        section = QVBoxLayout(self.infoPage)
        section.setContentsMargins(1, 1, 1, 1)
        from inspector import Inspector

        self.inspector = Inspector(w)
        section.addWidget(self.inspector.area)
        w.tabs.insertTab(0, self.infoPage, icon("info", INK["body"]), "Сведения")
        w.tabs.setCurrentIndex(0)
        self.tabKeys = ["info", "open", "peers", "track", "graph", "doc", "stats"]
        w.tabs.setTabIcon(0, icon("info", BLUE))
        self.segment = glass.Segment(w.tabs.tabBar())
        w.tabs.currentChanged.connect(self.transition)
        w.search.setObjectName("taskSearch")
        for key, a in w.actions.items():
            a.setToolTip(
                a.text().replace("＋ ", "Добавить ")
                + ("    " + a.shortcut().toString() if not a.shortcut().isEmpty() else "")
            )
        glass.controls(self)
        top.addWidget(w.bar)
        top.addWidget(self.hints["more"])
        self.compact = None
        self.searchInRail = True
        for element in [w.sidebar, w.search, self.options.button, *self.tools.values()]:
            element.style().unpolish(element)
            element.style().polish(element)
            element.updateGeometry()
        w.statusBar().setSizeGripEnabled(False)
        w.installEventFilter(self)
        right.installEventFilter(self)
        self.tabNames = [tr(w.tabs.tabText(i)) for i in range(w.tabs.count())]
        self.compact = None
        self.resize()
        self.selected()
        w.table.itemSelectionChanged.connect(self.selected)

    def selected(self):
        keys = self.w.selected()
        if self.w.tabs.currentIndex() == 0:
            self.inspector.refresh()
        for k in ("resume", "pause", "up", "down", "choose", "properties", "remove"):
            self.tools[k].setEnabled(
                len(keys) == 1 if k in ("choose", "properties") else bool(keys)
            )
        self.hints["quiet"].sync()

    def transition(self, i):
        if i < 0:
            return
        if i == 0:
            self.inspector.refresh()
        self.segment.change(i)

    def group_clicked(self, it, _):
        if it is self.filterToggle:
            self.unfolded = not self.unfolded
            self.fold_filters()
        elif not it.data(Qt.UserRole):
            self.w.sidebar.setExpanded(self.w.sidebar.indexFromItem(it), not it.isExpanded())

    def fold_filters(self):
        for it in self.extraFilters:
            it.setHidden(not (self.unfolded or it.isSelected() or not it.text(0).endswith("  (0)")))
        self.filterToggle.setData(0, Qt.UserRole + 3, self.unfolded)

    def refresh(self):
        self.fold_filters()
        w = self.w
        count = sum(not r.isHidden() for r in w.rows.values())
        mode, title = w.sidebar.selected_key() if w.e.c["sidebar"] else ("status", "Все торренты")
        self.title = tr(title or mode) if mode == "status" or not title else title
        self.head.setAccessibleName(self.title)
        self.head.setText(
            self.head.fontMetrics().elidedText(
                self.title,
                Qt.ElideMiddle,
                max(
                    128,
                    self.right.width()
                    - (
                        self.headerTop.sizeHint().width()
                        if self.header.direction() == QBoxLayout.LeftToRight
                        else 10
                    )
                    - (64 if self.searchInRail else 306),
                ),
            )
        )
        self.count.setText(str(count))
        self.empty.refresh(
            not count,
            bool(w.rows or w.search.text() or mode != "status" or title != "Все торренты"),
        )
        self.selected()

    def eventFilter(self, obj, event):
        if obj is self.railViewport:
            if (
                event.type()
                in (QEvent.MouseButtonPress, QEvent.MouseButtonRelease, QEvent.MouseButtonDblClick)
                and event.button() == Qt.LeftButton
            ):
                item = self.w.sidebar.itemAt(event.position().toPoint())
                if item is self.filterToggle:
                    if event.type() == QEvent.MouseButtonPress:
                        self.group_clicked(item, 0)
                    return True
        elif obj is self.w.sidebar:
            if (
                event.type() == QEvent.KeyPress
                and event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space)
                and obj.currentItem() is self.filterToggle
            ):
                if not event.isAutoRepeat():
                    self.group_clicked(self.filterToggle, 0)
                return True
        elif event.type() == QEvent.Resize:
            self.resize()
            if obj is self.w and hasattr(self.w, "_status_parts"):
                self.w.fit_status()
        return False

    def size_tabs(self):
        width = self.right.width()
        mode = 0 if width < 768 else 1 if width < 895 else 2
        if mode == self.compact:
            return
        self.compact = mode
        tabs = self.w.tabs
        tabs.tabBar().setStyleSheet(
            ["QTabBar::tab{padding:6px 17px}", "QTabBar::tab{padding:6px 4px;font-size:12px}", ""][
                mode
            ]
        )
        tabs.setIconSize(QSize(21, 21) if not mode else QSize(18, 18))
        for i, name in enumerate(self.tabNames):
            tabs.setTabText(i, name if mode else "")
            tabs.setTabToolTip(i, "")
            tabs.tabBar().setAccessibleTabName(i, name)

    def resize(self):
        width = self.right.width()
        wantRail = self.w.e.c["sidebar"]
        if self.searchInRail != wantRail:
            self.searchInRail = wantRail
            if wantRail:
                self.rail.insertWidget(1, self.w.search)
            else:
                self.titleBox.addWidget(self.w.search)
            self.w.search.setMaximumWidth(16777215 if wantRail else 240)
            self.w.search.show()
        self.size_tabs()
        row = width > (812 if wantRail else 1100)
        self.header.setDirection(QBoxLayout.LeftToRight if row else QBoxLayout.TopToBottom)
        for k, b in self.tools.items():
            text = (
                (k == "file" and (width >= 720 and not row or width >= 910 and row))
                or (k == "magnet" and width > 1090)
                or (k in ("resume", "pause") and width >= 1300)
            )
            compact = width < 700
            if compact:
                b.setFixedWidth(32 if k not in ("file", "magnet") else 42)
            else:
                b.setMinimumWidth(0)
                b.setMaximumWidth(16777215)
            b.setIconSize(QSize(19, 19) if width >= 600 else QSize(17, 17))
            b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon if text else Qt.ToolButtonIconOnly)
            self.hints[k].sync()
        if hasattr(self, "title"):
            self.refresh()
