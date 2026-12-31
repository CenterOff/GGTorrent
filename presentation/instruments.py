import json
from functools import lru_cache
from math import sin, cos, radians
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QPixmap, QColor, QPen
from PySide6.QtWidgets import QApplication
from lang import tr, decimal, quantity
from activity import text
import skin

ROOT = skin.ROOT / "instruments"
MOTION = json.loads((ROOT / "ease.json").read_text("utf8"))


@lru_cache(maxsize=16)
def artwork(name):
    return QPixmap(str(ROOT / (name + ".png")))


def draw(p, rect, name):
    pix = artwork(name)
    p.drawPixmap(QRectF(rect), pix, QRectF(pix.rect()))


def scale_limit(peak):
    for factor in (1, 10, 100, 1000, 10000):
        for step in (1, 2.5, 5, 7.5, 10):
            if step * factor >= peak:
                return step * factor
    return peak


def face(plot, p, size, active):
    night = QApplication.instance().ggDark
    p.save()
    p.translate(
        plot.width() - size if plot.isRightToLeft() else 0, (plot.height() - 228 * size / 240) / 2
    )
    p.scale(size / 240, size / 240)
    p.setLayoutDirection(Qt.LeftToRight)
    draw(p, QRectF(0, 0, 240, 228), "face-night" if night else "face")
    sweep = plot.fraction
    if sweep > 0:
        p.setPen(QPen(QColor(active), 5, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(QRectF(22, 16, 196, 196), 210 * 16, round(-240 * 16 * sweep))
    for i in range(6):
        a = radians(-120 + 48 * i)
        x, y = 120 + 67 * sin(a), 114 - 67 * cos(a)
        tick = plot.ceiling * i / 5
        s = str(int(tick)) if tick.is_integer() else decimal(tick)
        text(
            p,
            QRectF(x - 24, y - 9, 48, 18),
            s,
            11 if tick < 10000 else 10,
            "body",
            True,
            Qt.AlignCenter,
        )
    p.save()
    p.translate(120, 114)
    p.rotate(-120 + 240 * sweep)
    draw(p, QRectF(-14, -97, 28, 122), "needle")
    p.restore()
    row = plot.data[plot.direction]
    value = plot.final[plot.direction] if plot.final else row[-1] if row else None
    if plot.waiting:
        p.setPen(QPen(QColor(active), 3, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(QRectF(109, 158, 22, 22), -plot.angle * 16, 110 * 16)
    else:
        s = decimal(value) if value is not None else "—"
        text(
            p,
            QRectF(47, 150, 146, 40),
            quantity(s),
            29 if len(s) > 5 else 34,
            "ink",
            True,
            Qt.AlignCenter,
        )
    text(
        p,
        QRectF(67, 134, 106, 20),
        tr(("Приём", "Отдача")[plot.direction]),
        12,
        active,
        True,
        Qt.AlignCenter,
    )
    text(p, QRectF(70, 188, 100, 18), tr("Мбит/с"), 12, "muted", False, Qt.AlignCenter)
    p.restore()
