from PySide6.QtCore import Qt, QEvent, QPoint, QRect, QRectF, QSize, QTimer
from PySide6.QtGui import QIcon, QPainter, QColor, QPen
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)
from presentation.instruments import artwork, draw, MOTION
from lang import tr, quantity
from networking import direct, route_health
import skin


def symbol(state):
    return "blocked" if state == "missing" else state


def caption(state):
    return tr(route_health.TEXT[state])


def flags():
    return Qt.TextWordWrap | Qt.AlignVCenter | Qt.AlignLeading


class RouteSwitch(QCheckBox):
    def __init__(self, title):
        super().__init__(title)
        self.position = 0.0
        policy = QSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)
        self.setFocusPolicy(Qt.StrongFocus)
        self.toggled.connect(self.slide)

    def slide(self, on):
        start = self.position

        def step(f):
            self.position = start + (int(on) - start) * f
            self.update()

        if self.isVisible():
            skin.animate(self, MOTION["toggle"], step)
        else:
            step(1)

    def heightForWidth(self, width):
        size = self.fontMetrics().boundingRect(
            QRect(0, 0, max(80, width - 72), 1000), flags(), self.text()
        )
        return max(40, size.height() + 14)

    def sizeHint(self):
        return QSize(500, self.heightForWidth(500))

    def minimumSizeHint(self):
        return QSize(220, 40)

    def hitButton(self, point):
        return self.rect().contains(point)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        rtl = self.isRightToLeft()
        r = self.rect()
        if self.isEnabled() and self.underMouse():
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(skin.INK["hover"]))
            p.drawRoundedRect(r, 10, 10)
        if self.hasFocus() and self.property("keyFocus"):
            p.setPen(QPen(QColor(skin.INK["primary"]), 1.5))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r.adjusted(1, 1, -1, -1), 10, 10)
        p.setPen(QColor(skin.INK["body" if self.isEnabled() else "muted"]))
        p.drawText(r.adjusted(62 if rtl else 7, 2, -7 if rtl else -62, -2), flags(), self.text())
        p.translate(7 if rtl else r.width() - 51, (r.height() - 25) / 2)
        p.scale(0.9, 0.9)
        alpha = 1 if self.isEnabled() else 0.44
        p.setOpacity(alpha)
        draw(
            p,
            QRectF(0, 0, 48, 28),
            "switch-night" if QApplication.instance().ggDark else "switch-off",
        )
        p.setOpacity(alpha * self.position)
        draw(p, QRectF(0, 0, 48, 28), "switch-on")
        p.setOpacity(alpha)
        x = 1 + 20 * (1 - self.position if rtl else self.position)
        draw(p, QRectF(x, 1, 26, 26), "knob")
        p.end()


class Shield(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(46, 46)
        self.state = "off"
        self.frame = 0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.advance)

    def sync(self, state):
        self.state = state
        if state == "checking" and self.isVisible() and skin.enabled():
            if not self.timer.isActive():
                self.timer.start(17)
        else:
            self.timer.stop()
        self.update()

    def advance(self):
        self.frame = (self.frame + 1) % len(MOTION["checking"])
        self.update()

    def showEvent(self, event):
        self.sync(self.state)

    def hideEvent(self, event):
        self.timer.stop()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        size = 42 * (MOTION["checking"][self.frame] if self.timer.isActive() else 1)
        draw(p, QRectF((46 - size) / 2, (46 - size) / 2, size, size), symbol(self.state))
        p.end()


class RouteCard(QFrame):
    def __init__(self, parent=None, hover=False):
        super().__init__(parent)
        self.setObjectName("vpnHover" if hover else "vpnSummary")
        self.hover = hover
        self.shield = Shield()
        col = QVBoxLayout(self)
        col.setContentsMargins(14, 12, 14, 12)
        col.setSpacing(8)
        row = QHBoxLayout()
        col.addLayout(row)
        row.addWidget(self.shield)
        lines = QVBoxLayout()
        row.addLayout(lines, 1)
        lines.setSpacing(3)
        self.verdict = skin.label("", "vpnVerdict")
        self.info = skin.label("", "vpnInfo")
        self.detail = skin.label("", "vpnDetail")
        for field in (self.verdict, self.info, self.detail):
            field.setWordWrap(True)
            field.setTextFormat(Qt.PlainText)
            field.setProperty("literal", True)
        lines.addWidget(self.verdict)
        lines.addWidget(self.info)
        col.addWidget(self.detail)
        if hover:
            self.setAttribute(Qt.WA_TransparentForMouseEvents)
            self.hide()
            self.opacity = QGraphicsOpacityEffect(self)
            self.setGraphicsEffect(self.opacity)

    def display(self, path, state, active, verify, pending=False):
        network = direct.vpn_text(path)
        message = caption(state)
        if not path.known:
            state = "unknown"
            message = tr("Сеть недоступна")
        elif active and not path.ip:
            state = "missing"
            message = caption(state)
        elif not path.vpn:
            state = "off"
            message = caption(state)
        elif pending and active and verify:
            state = "unknown"
            message = tr("Нажмите «Применить» для проверки маршрута.")
        elif not active or not verify:
            state = "unknown"
            message = tr(
                "Прямое подключение выключено" if not active else "Проверка маршрута выключена"
            )
        self.shield.sync(state)
        self.verdict.setText(message)
        target = path.adapter or tr("Нет прямого подключения")
        if not self.hover and path.ip:
            target += " · " + quantity(path.ip)
        parts = [network] if path.vpn and path.known else []
        if path.known:
            parts.append(tr("Без VPN") + " · " + target)
        self.info.setText(("\n" if self.hover else "      ").join(parts))
        self.info.setVisible(bool(parts))
        if self.hover:
            detail = tr("Нажмите VPN, чтобы открыть настройки")
        elif active:
            detail = tr(
                "При прямом подключении пиры увидят IP провайдера. Если прямой маршрут пропадёт, обмен остановится. VPN может блокировать прямой доступ."
            )
        else:
            detail = ""
        self.detail.setText(detail)
        self.detail.setVisible(bool(detail))


def show_route(dialog):
    direct_on = dialog.fields["direct"].isChecked()
    verify = dialog.fields["verify_route"]
    dialog.fields["bind"].setEnabled(not direct_on)
    verify.setEnabled(direct_on)
    window = dialog.parentWidget()
    engine = getattr(window, "e", None)

    path = engine.path if engine is not None else direct.detect()
    monitor = getattr(window, "route_health", None)
    pending = bool(
        engine
        and (direct_on != engine.c["direct"] or verify.isChecked() != engine.c["verify_route"])
    )
    state = (
        monitor.result
        if monitor and monitor.key and monitor.key[0] == path and not pending
        else "unknown"
    )
    dialog.route_card.display(path, state, direct_on, verify.isChecked(), pending)


class RouteButton(QPushButton):
    def __init__(self, window):
        super().__init__("VPN", window)
        self.w = window
        self.setObjectName("vpnButton")
        self.setFocusPolicy(Qt.StrongFocus)
        self.setFixedSize(79, 32)
        self.setIconSize(QSize(22, 22))
        self.card = None
        self.delay = QTimer(self)
        self.delay.setSingleShot(True)
        self.delay.timeout.connect(self.reveal)
        self.pressed.connect(self.dismiss)
        self.anim = QTimer(self)
        self.anim.timeout.connect(self.advance_icon)
        self.frame = 0
        self.hide()

    def advance_icon(self):
        self.frame = (self.frame + 1) % len(MOTION["checking"])
        size = round(22 * MOTION["checking"][self.frame])
        self.setIconSize(QSize(size, size))

    def refresh(self):
        state = self.w.route_health.result
        visible = state != "off"
        self.setVisible(visible)
        if state != self.property("verdict"):
            self.setProperty("verdict", state)
            self.setIcon(QIcon(artwork(symbol(state))))
            self.setAccessibleName("VPN · " + caption(state))
            self.setAccessibleDescription(tr("Открыть настройки соединения"))
            self.setIconSize(QSize(22, 22))
        if state == "checking" and self.isVisible() and skin.enabled():
            if not self.anim.isActive():
                self.anim.start(32)
        else:
            self.anim.stop()
        if self.card and self.card.isVisible():
            self.position_card()
        return self.width() + 6 if visible else 0

    def position_card(self):
        e = self.w.e
        card = self.card
        card.display(e.path, self.w.route_health.result, e.c["direct"], e.c["verify_route"])
        width = min(344, self.w.width() - 24)
        card.setFixedWidth(width)
        card.layout().activate()
        height = card.layout().totalHeightForWidth(width)
        card.resize(width, max(height, card.minimumSizeHint().height()))
        pt = self.mapTo(self.w, QPoint(0, 0))
        left = pt.x() if self.isRightToLeft() else pt.x() + self.width() - width
        card.move(
            min(max(12, left), self.w.width() - width - 12), max(10, pt.y() - card.height() - 8)
        )

    def reveal(self):
        if not self.isVisible() or self.isDown() or not (self.underMouse() or self.hasFocus()):
            return
        if self.card is None:
            self.card = RouteCard(self.w, True)
        self.position_card()
        self.card.show()
        self.card.raise_()
        skin.animate(self.card, MOTION["card"], self.card.opacity.setOpacity)

    def dismiss(self):
        self.delay.stop()
        if self.card:
            self.card.hide()

    def event(self, event):
        kind = event.type()
        if kind == QEvent.ToolTip:
            return True
        if hasattr(self, "delay"):
            if kind == QEvent.Enter:
                self.delay.start(220)
            elif kind == QEvent.FocusIn and event.reason() in (
                Qt.TabFocusReason,
                Qt.BacktabFocusReason,
            ):
                self.delay.start(100)
            elif kind in (QEvent.Hide, QEvent.WindowDeactivate, QEvent.FocusOut, QEvent.Leave):
                self.dismiss()
                if kind == QEvent.Hide:
                    self.anim.stop()
            elif kind == QEvent.KeyPress and event.key() == Qt.Key_Escape:
                self.dismiss()
        return super().event(event)
