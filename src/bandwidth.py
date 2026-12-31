import queue, threading
from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (
    QPushButton,
    QLabel,
    QHBoxLayout,
    QComboBox,
    QWidget,
    QVBoxLayout,
    QGridLayout,
    QDoubleSpinBox,
    QCheckBox,
    QSizePolicy,
)
from networking.throughput import measure
from lang import tr, decimal, quantity
from activity import Switch
from presentation.channel_ui import (
    MeasureButton,
    Plot,
    Timings,
    PathsView,
    label,
    art,
    state,
    limits,
    pad_color,
    path_caption,
)

GAME_FIELDS = ("gaming", "game_auto", "game_profile", "latency_ms")


def run_test(ip, events, stop):
    try:
        result = measure(ip, lambda msg: events.put(("progress", msg)), stop.is_set)
        events.put(("result", result))
    except Exception as ex:
        events.put(("error", str(ex)))


def icon_label(name, size):
    icon = QLabel()
    icon.setFixedSize(size, size)
    icon.setScaledContents(True)
    icon.setPixmap(art(name))
    return icon


def column(widget, margin=0):
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(margin, margin, margin, margin)
    layout.setSpacing(7)
    return layout


class Limits:
    def __init__(self, dialog, layout, description, tip):
        self.d = dialog
        self.f = dialog.fields
        self.e = getattr(dialog.parent(), "e", None)
        self.busy = False
        self.buttons = {}
        self.server = ""
        self.limited = False
        self.result = None
        self.timer = QTimer(dialog)
        self.timer.timeout.connect(self.poll)
        dialog.finished.connect(self.cancel)
        self.tabs = Switch([tr("Замер"), tr("Игровой режим"), tr("Лимиты")], 0)
        for b in self.tabs.group.buttons():
            b.setToolTip("")
            b.setObjectName("speedTab")
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        layout.addWidget(self.tabs)
        self.pages = [QWidget() for _ in range(3)]
        for p in self.pages:
            layout.addWidget(p)
        self.build_measure(column(self.pages[0]))
        self.build_game(column(self.pages[1]), tip)
        self.build_limits(column(self.pages[2]), description)
        self.tabs.group.idClicked.connect(self.section)
        self.section(0)
        self.live = QTimer(dialog)
        self.live.timeout.connect(self.snapshot)
        self.live.start(1000)
        dialog.finished.connect(self.live.stop)

    def section(self, index):
        self.tabs.group.button(index).setChecked(True)
        for i, p in enumerate(self.pages):
            p.setVisible(i == index)
        if index == 1:
            self.snapshot()
        self.d.stack.widget(self.d.speed_index).verticalScrollBar().setValue(0)

    def build_measure(self, v):
        self.plot = Plot()
        v.addWidget(self.plot)
        self.details = Timings()
        v.addWidget(self.details)
        top = QHBoxLayout()
        v.addLayout(top)
        self.measure_button = MeasureButton()
        self.measure_button.clicked.connect(self.launch)
        top.addWidget(self.measure_button)
        self.use = QPushButton(tr("Взять замер за основу"))
        self.use.setAutoDefault(False)
        self.use.clicked.connect(self.adopt)
        self.use.setEnabled(False)
        top.addWidget(self.use)
        top.addStretch()
        self.note = label("", "netFigure")
        v.addWidget(self.note)
        self.note.hide()
        self.warning = label(
            "HOSTKEY, Cloudflare, Clouvider · до 768 МиБ. Шлюз, 1.1.1.1 и 8.8.8.8. Запускайте вне игры и без активных загрузок."
        )
        v.addWidget(self.warning)
        compare = QCheckBox(tr("Сравнить с тарифом"))
        v.addWidget(compare)
        plan = QWidget()
        v.addWidget(plan)
        plan.hide()
        compare.toggled.connect(plan.setVisible)
        row = QHBoxLayout(plan)
        row.setContentsMargins(0, 0, 0, 0)
        self.tariff = []
        for arrow, title in [("↓", "Приём"), ("↑", "Отдача")]:
            field = QDoubleSpinBox()
            field.setRange(0, 100000)
            field.setDecimals(1)
            field.setSpecialValueText("—")
            field.setAccessibleName(
                tr("Сравнить с тарифом") + " · " + tr(title) + " " + tr("Мбит/с")
            )
            field.valueChanged.connect(self.compare)
            row.addWidget(QLabel(arrow))
            row.addWidget(field)
            self.tariff.append(field)
        row.addWidget(QLabel(tr("Мбит/с")))
        self.relative = label("", "netFigure")
        row.addWidget(self.relative, 1)

    def compare(self, *unused):
        values = []
        if self.result:
            for arrow, field, speed in zip("↓↑", self.tariff, self.result):
                if field.value():
                    values.append(arrow + " " + decimal(100 * speed / field.value()) + "%")
        self.relative.setText(quantity("   ".join(values)))

    def build_game(self, v, tip):
        current = QHBoxLayout()
        self.pad = icon_label("pad", 32)
        current.addWidget(self.pad)
        self.actual = label("", "netFigure")
        current.addWidget(self.actual, 1)
        v.addLayout(current)
        v.addWidget(self.f["gaming"])
        v.addWidget(self.f["game_auto"])
        for key in ("game_profile", "latency_ms"):
            row = QHBoxLayout()
            field = self.f[key]
            title = label(field.accessibleName(), "netLabel")
            title.setBuddy(field)
            row.addWidget(title, 1)
            row.addWidget(field)
            v.addLayout(row)
        self.requirement = label(
            "Измерьте канал или укажите скорость в Мбит/с для обоих направлений.", "insight"
        )
        v.addWidget(self.requirement)
        for key in ("gaming", "game_auto"):
            self.f[key].toggled.connect(self.check_config)
        self.f["game_profile"].currentIndexChanged.connect(self.check_config)
        self.notice = label()
        v.addWidget(self.notice)
        if self.e:
            self.paths = PathsView(self)
            v.addWidget(self.paths)
        v.addWidget(label(tip))

    def check_config(self, *args):
        active = self.f["gaming"].isChecked() or self.f["game_auto"].isChecked()
        adaptive = self.f["game_profile"].currentData() != 2
        self.f["latency_ms"].setEnabled(adaptive)
        self.requirement.setVisible(
            active and adaptive and not all(self.f[k].value() for k in ("line_down", "line_up"))
        )

    def snapshot(self):
        if not self.e or self.pages[1].isHidden():
            return
        e = self.e
        g = e.gov
        self.pad.setPixmap(art(pad_color(e)))
        summary = [tr("Сейчас"), state(e)]
        if not g.hold:
            summary.append(limits(e))
        self.actual.setText("  ·  ".join(filter(None, summary)))
        self.notice.setText(path_caption(g.paths))
        self.paths.update()

    def build_limits(self, layout, description):
        self.readout = label("", "netFigure")
        layout.addWidget(self.readout)
        self.units = QComboBox()
        self.units.addItems([tr("Мбит/с"), tr("МБ/с")])
        self.units.setAccessibleName(tr("Скорость"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(5)
        layout.addLayout(grid)
        for index, (key, title) in enumerate([("down", "Приём"), ("up", "Отдача")]):
            grid.addWidget(label(title, "netLabel"), 2 * index, 0, 2, 1)
            for i, value in enumerate((20, 50, 80, 0)):
                b = QPushButton(f"{value}%" if value else tr("Без лимита"))
                b.setObjectName("netPreset")
                b.setAutoDefault(False)
                b.setAccessibleName(tr(title) + " " + b.text())
                b.clicked.connect(lambda _, k=key, v=value: self.percent(k, v))
                grid.addWidget(b, 2 * index, i + 1)
                self.buttons[key, value] = b
            for i, value in enumerate((50, 100, 300)):
                b = QPushButton(str(value))
                b.setObjectName("netPreset")
                b.setAutoDefault(False)
                b.clicked.connect(lambda _, k=key, v=value: self.fixed(k, v))
                self.units.currentTextChanged.connect(
                    lambda u, btn=b, t=tr(title): btn.setAccessibleName(
                        t + " " + btn.text() + " " + u
                    )
                )
                b.setAccessibleName(tr(title) + " " + b.text() + " " + self.units.currentText())
                grid.addWidget(b, 2 * index + 1, i + 1)
            if not index:
                grid.addWidget(self.units, 1, 4)
            else:
                unit = QLabel(self.units.currentText())
                self.units.currentTextChanged.connect(unit.setText)
                grid.addWidget(unit, 3, 4, Qt.AlignCenter)
            for field in (key, "pct_" + key, "line_" + key):
                self.f[field].valueChanged.connect(self.refresh)
        layout.addWidget(label(description))
        for key in (
            "line_down",
            "line_up",
            "pct_down",
            "pct_up",
            "down",
            "up",
            "share",
            "reserve_pct",
            "alt_down",
            "alt_up",
            "per_upload",
            "rate_limit_ip_overhead",
        ):
            field = self.f[key]
            if isinstance(field, QCheckBox):
                layout.addWidget(field)
            else:
                row = QHBoxLayout()
                title = label(field.accessibleName(), "netLabel")
                title.setBuddy(field)
                row.addWidget(title, 1)
                row.addWidget(field)
                layout.addLayout(row)
        self.refresh()

    def refresh(self, *args):
        self.check_config()
        labels = []
        for k, icon in [("down", "↓"), ("up", "↑")]:
            pct = self.f["pct_" + k].value()
            cap = self.f["line_" + k].value()
            self.f[k].setEnabled(not pct)
            if pct:
                value = cap * pct / 100
                text = (
                    f"{pct}% = " + decimal(value) + " " + tr("Мбит/с")
                    if cap
                    else tr("Укажите скорость канала")
                )
            else:
                value = self.f[k].value() * 8192 / 1e6
                text = decimal(value) + " " + tr("Мбит/с") if value else tr("Без лимита")
            labels.append(quantity(icon + " " + text))
        self.readout.setText("     •     ".join(labels))

    def fixed(self, k, v):
        self.f["pct_" + k].setValue(0)
        self.f[k].setValue(round(v * (1000000 if self.units.currentIndex() else 125000) / 1024))

    def percent(self, k, v):
        self.f["pct_" + k].setValue(v)
        if not v:
            self.f[k].setValue(0)
        elif not self.f["line_" + k].value():
            self.f["line_" + k].setFocus()

    def message(self, s):
        self.note.setText((self.server + " · " if self.server and s else "") + s)
        self.note.setVisible(bool(s))

    def reset(self):
        self.cancel()
        self.server = ""
        self.limited = False
        self.result = None
        self.compare()
        self.message("")
        self.use.setEnabled(False)
        self.plot.reset()
        for cell in self.details.cells:
            cell.setText("—")

    def cancel(self, *args):
        if self.busy:
            self.stop.set()
            self.timer.stop()
            self.busy = False
            self.plot.waiting = False
            self.plot.update()
            self.measure_button.set_busy(False)

    def launch(self):
        if self.busy:
            self.cancel()
            self.message(tr("Замер отменён."))
            return

        config = self.d.values()
        ip = config["bind"]
        e = self.e
        direct_mode = config["direct"]
        if e and direct_mode:
            ip = e.effective_ip
        if e and (
            not e.online
            or not e.available()
            or direct_mode != e.c["direct"]
            or ip != e.effective_ip
        ):
            self.message(tr("Проверьте подключение и примените настройки сети."))
            return
        self.reset()
        self.stable = True
        self.events = queue.SimpleQueue()
        self.stop = threading.Event()
        self.busy = True
        self.plot.waiting = True
        self.plot.update()
        self.message(tr("Задержка до нагрузки"))
        self.measure_button.set_busy(True)
        self.timer.start(100)
        threading.Thread(target=run_test, args=(ip, self.events, self.stop), daemon=True).start()

    def poll(self):
        self.plot.waiting_step()
        while self.busy and not self.events.empty():
            kind, data = self.events.get()
            if kind == "progress":
                if isinstance(data, tuple):
                    if data[0] == "idle":
                        self.details.report(data[1])
                        self.message(tr("Задержка до нагрузки") + f" · {len(data[1])}/4")
                    elif data[0] == "server":
                        self.server = data[1]
                        self.message(tr("Подключение…"))
                    elif data[0] == "connect":
                        _, up, attempt, count, seconds, *streams = data
                        self.plot.direction = int(up)
                        self.plot.waiting = True
                        self.plot.update()
                        self.message(
                            ("↑ " if up else "↓ ")
                            + tr("Подключение…")
                            + f" {attempt}/2 · {count}/{streams[0] if streams else 4} · {seconds} "
                            + tr("с")
                        )
                    elif data[0] == "down":
                        _, idle, down = data
                        self.details.report(idle, down)
                        self.plot.data[0] = down.points or [down.mbps]
                        self.plot.waiting = False
                        self.plot.show_value(down.mbps)
                    elif data[0] == "limited":
                        self.limited = True
                        self.plot.reset()
                    elif data[0] == "point":
                        if self.limited:
                            continue
                        self.plot.point(data[1], data[2])
                        self.message(
                            ("↑ " if data[1] else "↓ ") + decimal(data[3]) + " / 6 " + tr("с")
                        )
                    else:
                        _, idle, down, up = data
                        self.limited = (
                            self.limited
                            or getattr(down, "limited", False)
                            or getattr(up, "limited", False)
                        )
                        self.stable = down.stable and up.stable
                        self.plot.data = [down.points, up.points]
                        self.details.report(idle, down, up)
                else:
                    self.message(tr(data))
                continue
            self.cancel()
            if kind == "error":
                self.plot.reset()
                self.message(tr(data[:140]))
                return
            if self.limited:
                self.plot.reset()
                self.message(tr("Недостаточно данных для замера"))
                return
            self.plot.final = data
            self.plot.direction = 0
            self.plot.show_value(data[0])
            peak = getattr(self.e, "torrent_reference", 0)
            if peak and data[0] < peak * 0.6:
                self.stable = False
                self.message(
                    tr("Замер ниже скорости торрентов")
                    + " · ↓ "
                    + decimal(peak)
                    + " "
                    + tr("Мбит/с")
                )
                return
            self.result = data
            self.compare()
            self.use.setEnabled(True)
            self.verdict = tr("Стабильно" if self.stable else "Нестабильно, повторите замер")
            self.message(self.verdict + " · " + tr("Замер можно перенести в лимиты."))
            if self.stable and not any(self.f["line_" + k].value() for k in ("down", "up")):
                self.adopt()

    def adopt(self):
        if not self.result:
            return
        for k, v in zip(("down", "up"), self.result):
            self.f["line_" + k].setValue(v)
        self.use.setEnabled(False)
        self.message(
            self.verdict + " · " + tr("Лимиты заполнены. Нажмите «Применить», чтобы сохранить.")
        )
