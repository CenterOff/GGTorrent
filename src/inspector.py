from PySide6.QtCore import Qt, QRect, QTimer
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import (
    QLabel,
    QApplication,
    QWidget,
    QSizePolicy,
    QVBoxLayout,
    QScrollArea,
    QBoxLayout,
)
from ui_inspector import Ui_Inspector
import time
from html import escape
import skin

from PySide6.QtGui import QSyntaxHighlighter, QTextCharFormat, QColor, QFont


class Fields(QSyntaxHighlighter):
    def highlightBlock(self, text):
        at = text.find("\t")
        if at <= 0:
            return
        fmt = QTextCharFormat()
        fmt.setFontWeight(QFont.DemiBold)
        fmt.setForeground(QColor(skin.INK["muted"]))
        self.setFormat(0, at, fmt)


class Progress(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.art = {
            k: QPixmap(str(skin.ROOT / f"part-{k}.png"))
            for k in ("ready", "active", "pause", "pending")
        }
        self.level = 0
        self.tone = "active"
        self.setAccessibleName("Загруженная доля выбранных данных")

    def set_amount(self, f, tone):
        self.level = max(0, min(1, f))
        self.tone = tone
        note = f"{self.level:.1%}".replace(".", ",")
        self.setToolTip(note)
        self.setAccessibleDescription(note)
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.rect().adjusted(0, 1, 0, -1)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(skin.INK["pending"]))
        p.drawRoundedRect(r, 3, 3)
        p.setClipRect(0, 0, round(r.width() * self.level), self.height())
        p.setBrush(QColor(skin.INK[self.tone]))
        p.drawRoundedRect(r, 3, 3)
        p.end()


class Inspector(QWidget):
    def __init__(self, w):
        super().__init__()
        self.w = w
        self.u = u = Ui_Inspector()
        u.setupUi(self)
        for label in self.findChildren(QLabel):
            label.setTextFormat(Qt.PlainText)
        self.key = None
        self.hashes = ""
        self.initialized = False
        self.expanded = False
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.restore_copy)
        self.bar = Progress(u.pieces)
        box = QVBoxLayout(u.pieces)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(self.bar)
        w.summary.setTabStopDistance(124)
        self.fields = Fields(w.summary.document())
        u.sheet.addWidget(w.summary, 1)
        w.summary.hide()
        u.note.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        u.progressLayout.setStretch(0, 1)
        u.note.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        u.percent.setMinimumWidth(56)
        u.percent.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        u.progressLayout.setSpacing(2)
        u.subject.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Preferred)
        u.subject.setMinimumWidth(55)
        u.headLayout.setStretch(1, 0)
        u.headLayout.insertStretch(3, 1)
        for i in range(6):
            name = getattr(u, "key" + str(i))
            name.setProperty("field", True)
            value = getattr(u, "value" + str(i))
            value.setProperty("number", True)
            value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            value.setTextInteractionFlags(Qt.TextSelectableByMouse)
        for b, k in [(u.copyHash, "copy"), (u.folder, "open"), (u.extra, "info")]:
            b.setIcon(skin.icon(k, skin.INK["body"]))
            b.setProperty("plain", True)
        u.copyHash.clicked.connect(self.copy)
        u.folder.clicked.connect(w.actions["open"].trigger)
        u.extra.clicked.connect(self.toggle)
        self.area = QScrollArea()
        self.area.setObjectName("inspectorScroll")
        self.area.setWidgetResizable(True)
        self.area.setMinimumHeight(72)
        self.area.setWidget(self)
        self.adapt()

    def restore_copy(self):
        self.u.copyHash.setMinimumWidth(0)
        self.u.copyHash.setMaximumWidth(16777215)
        self.u.copyHash.setIcon(skin.icon("copy", skin.INK["body"]))
        self.u.copyHash.setText("Копировать хеш")

    def copy(self):
        if self.key is None or self.key != self.w.current() or not self.hashes:
            return
        QApplication.clipboard().setText(self.hashes)
        self.u.copyHash.setFixedWidth(self.u.copyHash.width())
        self.u.copyHash.setIcon(skin.icon("ok", skin.GREEN))
        self.u.copyHash.setText("Скопировано")
        self.timer.start(1450)

    def toggle(self):
        if self.key is None:
            self.w.tabs.setCurrentIndex(6)
            return
        self.expanded = not self.expanded
        self.change_view()

    def change_view(self):
        self.w.summary.setVisible(self.expanded)
        self.u.body.setVisible(not self.expanded)
        b = self.u.extra
        text = ("Обзор" if self.expanded else "Подробнее") if self.key else "Статистика"
        b.setText(text)
        b.setToolTip(text)
        b.setAccessibleName(text)
        b.setIcon(
            skin.icon(
                ("collapse" if self.expanded else "info") if self.key else "stats", skin.INK["body"]
            )
        )
        self.adapt()

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        if hasattr(self, "area"):
            self.adapt()

    def adapt(self):
        width = self.width()
        u = self.u
        compact = width < 835
        if self.timer.isActive():
            self.timer.stop()
            self.restore_copy()
        u.sheet.setContentsMargins(
            5 if compact else 8, 6 if compact else 15, 5 if compact else 8, 6 if compact else 9
        )
        u.sheet.setSpacing(3 if compact else 7)
        u.grid0.setSpacing(2 if compact else 5)
        u.grid1.setSpacing(2 if compact else 5)
        u.headLayout.setSpacing(6 if compact else 9)
        for b in (u.folder, u.copyHash, u.extra):
            b.setToolButtonStyle(
                Qt.ToolButtonIconOnly if width < 860 else Qt.ToolButtonTextBesideIcon
            )
        u.extra.setFixedWidth(40 if width < 860 else 128)
        u.columns.setSpacing(13 if compact else 53)
        self.setMinimumHeight(120 if not self.expanded else 125)
        self.fit_text()
        QTimer.singleShot(0, self, self.fit_text)

    def fit_text(self):
        u = self.u
        room = max(65, self.width() - (498 if self.width() >= 860 else 287))
        if self.key is None:
            room = max(80, self.width() - 310)
        u.subject.setMaximumWidth(room)
        for l, limit in (
            (u.subject, room),
            (u.progressTitle, u.progressTitle.width()),
            (u.note, u.note.width()),
        ):
            t = l.accessibleName()
            l.setText(l.fontMetrics().elidedText(t, Qt.ElideMiddle, max(30, limit)))
            l.setToolTip("<qt>" + escape(t) + "</qt>" if t != l.text() else "")
        for i in range(6):
            l = getattr(u, "key" + str(i))
            l.setText(
                l.fontMetrics().elidedText(l.accessibleName(), Qt.ElideRight, max(20, l.width()))
            )

    def fill(self, name, status, ident, caption, percent, note, data, tone, warning=False):
        u = self.u
        u.mark.setPixmap(ident.pixmap(40, 40))
        for field, text in [(u.subject, name), (u.progressTitle, caption), (u.note, note)]:
            field.setAccessibleName(text)
        u.state.setText(status)
        ink = skin.INK
        skin.tint(
            u.state,
            ink["error"]
            if warning
            else ink["pause"]
            if status == "Пауза"
            else ink["up"]
            if self.key and tone == "ready"
            else ink["down"]
            if self.key
            else ink["muted"],
        )
        skin.tint(u.note, ink["error"] if warning else ink["muted"])
        u.percent.setText(
            "—"
            if percent is None
            else (f"{percent * 100:.1f}".removesuffix(".0").replace(".", ",") + " %")
        )
        skin.tint(u.percent, ink["up"] if tone == "ready" else ink["body"])
        self.bar.set_amount(percent or 0, tone)
        for i, (k, v) in enumerate(data):
            l = getattr(u, "key" + str(i))
            l.setAccessibleName(k)
            val = getattr(u, "value" + str(i))
            val.setText(v)
            val.setAccessibleName(k + "  " + v)
        self.fit_text()
        QTimer.singleShot(0, self, self.fit_text)

    def refresh(self):
        from client import size

        def fmt(n):
            return size(n).replace(".0 ", " ").replace(".", ",") if n else "0 Б"

        w = self.w
        sel = [k for k in w.selected() if k in w.status and k in w.e.handles]
        key = sel[0] if len(sel) == 1 else None
        u = self.u
        if key != self.key or not self.initialized:
            self.initialized = True
            self.key = key
            self.expanded = False
            self.timer.stop()
            self.restore_copy()
            u.folder.setVisible(key is not None)
            u.copyHash.setVisible(key is not None)
            self.change_view()
        self.hashes = ""
        if key:
            s, state = w.status[key]
            j = w.e.jobs[key]
            info = w.e.handles[key].info_hashes()
            self.hashes = " ".join(str(x) for x in (info.v1, info.v2) if not x.is_all_zeros())
            u.copyHash.setEnabled(bool(self.hashes))
            u.folder.setToolTip("Открыть папку · " + s.save_path)
            title = j["alias"] or s.name or "Magnet"
            total = s.total_wanted
            got = s.total_wanted_done
            error = w.e.errors.get(key) or (s.errc.message() if s.errc.value() else "")
            waiting = j["review"] or not s.has_metadata
            note = error or (
                "Дважды нажмите на задачу для выбора файлов" if j["review"] else s.save_path
            )
            caption = (
                "Выбор файлов"
                if j["review"]
                else "Получение метаданных"
                if waiting
                else fmt(got) + " из " + fmt(total)
            )
            self.fill(
                title,
                state,
                w.rows[key].icon(1),
                caption,
                None if waiting or not total else got / total,
                note,
                [
                    ("Приём", fmt(s.download_payload_rate) + "/с"),
                    ("Отдача", fmt(s.upload_payload_rate) + "/с"),
                    ("Осталось", fmt(max(0, total - got)) if not waiting else "—"),
                    ("Сиды", str(s.num_seeds)),
                    ("Пиры", str(max(0, s.num_peers - s.num_seeds))),
                    ("Ошибки хеша", fmt(s.total_failed_bytes)),
                ],
                "ready" if total and got == total else "pause" if state == "Пауза" else "active",
                bool(error),
            )
        else:
            ss = [w.status[k][0] for k in (sel or w.status)]
            total = sum(s.total_wanted for s in ss)
            got = sum(s.total_wanted_done for s in ss)
            done = sum(s.is_finished and s.has_metadata for s in ss)
            t = int(time.monotonic() - w.started)
            title = "Выбрано задач  " + str(len(sel)) if sel else "Текущий сеанс"
            state = "" if sel else f"{t // 3600:02}:{t // 60 % 60:02}:{t % 60:02}"
            rx, tx = (
                (sum(s.all_time_download for s in ss), sum(s.all_time_upload for s in ss))
                if sel
                else w.e.traffic
            )
            self.fill(
                title,
                state,
                skin.icon("choose" if sel else "graph", skin.BLUE),
                f"Завершено {done} из {len(ss)}" if ss else "Список пуст",
                got / total if total else None,
                "Общий размер  " + fmt(total) if ss else "Добавьте файл .torrent или magnet-ссылку",
                [
                    ("Получено", fmt(rx)),
                    ("Отдано", fmt(tx)),
                    ("Осталось", fmt(max(0, total - got))),
                    ("Сиды", str(sum(s.num_seeds for s in ss))),
                    ("Пиры", str(sum(max(0, s.num_peers - s.num_seeds) for s in ss))),
                    ("Ошибки хеша", fmt(sum(s.total_failed_bytes for s in ss))),
                ],
                "ready" if total and got == total else "active",
            )
