from PySide6.QtWidgets import QWidget
from PySide6.QtGui import QPixmap, QPainter, QPainterPath, QIcon, QColor
from PySide6.QtCore import Qt, QEvent, QRect, QRectF, QTimer
import skin


class Pulse(QWidget):
    frames = {}

    def __init__(self, button):
        super().__init__(button)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setFocusPolicy(Qt.NoFocus)
        self.frame = None
        self.setGeometry(button.rect())

    def display(self, key, i):
        if (key, i) not in self.frames:
            self.frames[key, i] = QPixmap(str(skin.ROOT / "motion" / f"{key}{i}.png"))
        self.frame = self.frames[key, i]
        self.setGeometry(self.parentWidget().rect())
        self.show()
        self.raise_()
        self.update()

    def paintEvent(self, ev):
        if not self.frame:
            return
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        path = QPainterPath()
        radius = min(19, self.height() / 2 - 1)
        path.addRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), radius, radius)
        p.setClipPath(path)

        width = max(self.width(), round(self.height() * 240 / 88))
        p.drawPixmap(QRect((self.width() - width) // 2, 0, width, self.height()), self.frame)
        p.end()


def play(b, ev):
    tp = ev.type()
    if tp in (QEvent.KeyPress, QEvent.KeyRelease) and (
        ev.isAutoRepeat() or ev.key() not in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter)
    ):
        return
    if tp in (QEvent.MouseButtonPress, QEvent.MouseButtonRelease) and ev.button() != Qt.LeftButton:
        return
    if not hasattr(b, "pulse"):
        if not b.isEnabled() or not b.isVisible() or not skin.enabled():
            return
        b.pulse = Pulse(b)
        b.held = False
        b.amount = 1.0
        b.source = b.icon()
        b.lastIcon = b.source.cacheKey()
    if b.icon().cacheKey() != b.lastIcon:
        b.source = b.icon()
        b.lastIcon = b.source.cacheKey()
    if tp in (QEvent.Hide, QEvent.EnabledChange, QEvent.WindowDeactivate) or not skin.enabled():
        b.held = False
        skin.animate(b, [1], lambda f: None)
        b.pulse.hide()
        b.setIcon(b.source)
        b.lastIcon = b.source.cacheKey()
        b.amount = 1.0
        return
    if not b.isEnabled():
        return
    if tp in (QEvent.MouseButtonPress, QEvent.KeyPress):
        name = "touch"
        b.held = True
    elif tp in (QEvent.MouseButtonRelease, QEvent.KeyRelease):
        if not b.held:
            return
        name = "lift"
        b.held = False
    elif tp == QEvent.Leave:
        name = "lift" if b.held else "leave"
        b.held = False
    elif b.held:
        return
    else:
        name = "focus"
    seq = skin.MOTION.get(name, skin.MOTION["focus"][::-1])
    start = b.amount
    if name == "lift":
        start = min(start, 0.94)
    if name in ("focus", "leave"):
        b.pulse.hide()

    def frame(i):
        if b.icon().cacheKey() != b.lastIcon:
            b.source = b.icon()
            b.lastIcon = b.source.cacheKey()
        amount = seq[i] + (start - seq[0]) * max(0, 1 - i / (len(seq) - 1))
        if name in ("touch", "lift"):
            if i == len(seq) - 1 and name == "lift":
                b.pulse.hide()
            else:
                b.pulse.display(name, i)
        b.amount = amount
        if not b.source.isNull():
            if abs(amount - 1) < 0.001:
                b.setIcon(b.source)
            else:
                pm = QPixmap(96, 96)
                pm.fill(Qt.transparent)
                p = QPainter(pm)
                p.setRenderHint(QPainter.SmoothPixmapTransform)
                pad = round(48 * (1 - amount))
                offset = round(max(0, 1 - amount) * 48)
                p.drawPixmap(
                    QRect(pad, pad + offset, 96 - 2 * pad, 96 - 2 * pad), b.source.pixmap(96, 96)
                )
                p.end()
                b.setIcon(QIcon(pm))
            b.lastIcon = b.icon().cacheKey()

    skin.animate(b, range(len(seq)), frame)


class Tint(QWidget):
    def __init__(self, b):
        super().__init__(b)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.alpha = 0
        self.hide()
        b.installEventFilter(self)
        b.toggled.connect(self.flash)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        color = QColor(skin.INK["primary"])
        color.setAlpha(self.alpha)
        p.setBrush(color)
        p.setPen(Qt.NoPen)
        radius = min(18, self.height() / 2)
        p.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), radius, radius)
        p.end()

    def flash(self, *_):
        self.fade(0, True)

    def fade(self, target, flash=False):
        b = self.parentWidget()
        if not b.isVisible() or not b.isEnabled() or not skin.enabled():
            if getattr(self, "_motion", None):
                self._motion.stop()
            self.alpha = 0
            self.hide()
            return
        start = self.alpha
        self.setGeometry(b.rect())
        self.show()
        self.raise_()

        def step(f):
            self.alpha = max(
                0, round(start + (target - start) * f + (140 * f * (1 - f) if flash else 0))
            )
            if f == 1 and not target:
                self.hide()
            self.update()

        skin.animate(
            self, skin.MOTION["glide"] if flash else (0, 0.25, 0.5, 0.7, 0.85, 0.96, 1), step
        )

    def eventFilter(self, b, ev):
        t = ev.type()
        if t == QEvent.Enter:
            self.fade(15)
        elif t in (QEvent.Leave, QEvent.EnabledChange, QEvent.Hide):
            self.fade(0)
        elif t == QEvent.Resize:
            self.setGeometry(b.rect())
        return False


def tint_button(b):
    if not hasattr(b, "ggTint"):
        b.ggTint = Tint(b)
