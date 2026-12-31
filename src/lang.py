import json
from pathlib import Path
from PySide6.QtCore import QObject, QEvent, Qt, QLocale
from PySide6.QtWidgets import (
    QAbstractButton,
    QLabel,
    QLineEdit,
    QGroupBox,
    QDialog,
    QTabWidget,
    QTreeWidget,
    QMenu,
    QMenuBar,
    QMessageBox,
)

CODES = ("ru", "en", "es", "zh", "hi", "ar", "pt")
catalog = {}
current = "ru"


def quantity(value):
    return "\u2066" + value + "\u2069" if current == "ar" else value


def decimal(value):
    number = f"{value:.1f}"
    return number.replace(".", ",") if current in ("ru", "es", "pt") else number


def tr(s):
    if not catalog or not isinstance(s, str):
        return s
    key = s.strip()
    if key in catalog:
        return s.replace(key, catalog[key])
    return s


class Localize(QObject):
    def eventFilter(self, w, event):
        if event.type() != QEvent.Show:
            return False
        if not catalog and not isinstance(w, QMessageBox):
            return False
        if isinstance(w, (QAbstractButton, QLabel, QLineEdit, QGroupBox)):
            w.setToolTip(tr(w.toolTip()))
            if isinstance(w, QLineEdit):
                w.setPlaceholderText(tr(w.placeholderText()))
            elif isinstance(w, QGroupBox):
                w.setTitle(tr(w.title()))
            elif not isinstance(w, QLabel) or (
                not w.property("literal") and not w.openExternalLinks()
            ):
                t = w.text()
                if t != tr(t):
                    w.setText(tr(t))
        elif isinstance(w, QDialog):
            w.setWindowTitle(tr(w.windowTitle()))
            if isinstance(w, QMessageBox):
                for role, key in (
                    (QMessageBox.Yes, "Да"),
                    (QMessageBox.No, "Нет"),
                    (QMessageBox.Cancel, "Отмена"),
                ):
                    button = w.button(role)
                    if button:
                        button.setText(tr(key))
                custom = getattr(w.parentWidget(), "format_question", None)
                if custom and w.button(QMessageBox.Yes) and w.button(QMessageBox.No):
                    custom(w)
        elif isinstance(w, QTabWidget):
            for i in range(w.count()):
                w.setTabText(i, tr(w.tabText(i)))
        elif isinstance(w, QTreeWidget):
            h = w.headerItem()
            if h:
                for i in range(w.columnCount()):
                    h.setText(i, tr(h.text(i)))
        elif isinstance(w, (QMenu, QMenuBar)):
            for a in w.actions():
                t = a.text()
                if t != tr(t):
                    a.setText(tr(t))
        return False


def install(app, index):
    global catalog, current
    current = code = CODES[index]
    catalog = (
        {}
        if not index
        else json.loads(
            (Path(__file__).parent / "assets" / "locales" / (code + ".json")).read_text("utf8")
        )
    )
    if index:
        catalog.update(
            dict(
                zip(
                    ("Б", "КиБ", "МиБ", "ГиБ", "ТиБ", "/с", "Мбит/с"),
                    ("B", "KiB", "MiB", "GiB", "TiB", "/s", "Mbps"),
                )
            )
        )
    if not hasattr(app, "localizer"):
        app.localizer = Localize(app)
    app.removeEventFilter(app.localizer)
    app.installEventFilter(app.localizer)
    app.setLayoutDirection(Qt.RightToLeft if code == "ar" else Qt.LeftToRight)
