from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QFormLayout,
    QPushButton,
    QLineEdit,
    QComboBox,
    QSpinBox,
    QLabel,
    QListWidget,
    QCheckBox,
    QMessageBox,
    QApplication,
)
from PySide6.QtCore import Qt
from queue import SimpleQueue
import time, threading, uuid
from services import subscriptions as rss
import updater


def button(row, name, callback):
    b = QPushButton(name)
    b.setAutoDefault(False)
    b.clicked.connect(callback)
    row.addWidget(b)
    return b


def label(layout, text):
    w = QLabel(text)
    w.setTextFormat(Qt.PlainText)
    w.setWordWrap(True)
    layout.addWidget(w)
    return w


class Services:
    def __init__(self, w):
        self.w = w
        self.e = w.e
        self.next = {}
        self.queue = SimpleQueue()
        self.pending = set()
        self.info = {}
        self.ready = None
        self.on_exit = False
        self.dialog = None
        self.started = time.monotonic()
        self.update_note = "Текущая версия " + updater.VERSION
        self.e.c.setdefault("feeds", [])
        self.e.c.setdefault("rss_seen", [])
        settings = self.e.c.setdefault("updates", {"repo": "", "mode": 0})
        settings.setdefault("channel", "stable")
        if updater.REPOSITORY and not settings["repo"]:
            updater.validate_repo(updater.REPOSITORY)
            settings["repo"] = updater.REPOSITORY
            settings["channel"] = updater.VERSION.partition("-")[2] or "stable"

    def run(self, key, fn, done):
        if key in self.pending:
            return False
        if not self.e.online or not self.e.available():
            raise ValueError("Нет выбранного интерфейса. Проверьте раздел «Соединение».")

        def work():
            try:
                self.queue.put((key, done, fn(), None))
            except Exception as ex:
                self.queue.put((key, done, None, type(ex).__name__))

        self.pending.add(key)
        threading.Thread(target=work, daemon=True).start()
        return True

    def scan(self, r):
        key = r["id"]
        ip = self.e.c["bind"]
        seen = set(self.e.c["rss_seen"])

        def done(rows, error):
            if r not in self.e.c["feeds"]:
                return
            if error:
                self.info[key] = "Ошибка RSS · " + error
            else:
                count = 0
                failed = 0
                for token, title, src in rows:
                    if token in self.e.c["rss_seen"]:
                        continue
                    try:
                        rss.add_entry(self.e, r, src)
                        count += 1
                    except Exception:
                        failed += 1
                        continue
                    self.e.c["rss_seen"] = (self.e.c["rss_seen"] + [token])[-5000:]
                self.e.persist()
                self.info[key] = f"Добавлено {count} · ошибок {failed}"
            self.w.record("RSS · " + self.info[key])

        if self.run(key, lambda: rss.fetch(r, ip, seen), done):
            self.info[key] = "Проверка…"
            self.next[key] = time.monotonic() + r["minutes"] * 60

    def check(self):
        opts = self.e.c["updates"]
        repo = opts["repo"]
        updater.validate_repo(repo)
        ip = self.e.c["bind"]

        def done(item, error):
            if opts != self.e.c["updates"]:
                return
            self.ready = item
            self.on_exit = False
            if error:
                self.update_note = "Не удалось проверить релизы · " + error
            elif not item:
                self.update_note = "Новых версий нет"
            else:
                self.update_note = "Подпись проверена. Загружена версия " + item[1]
                if updater.installed() and opts["mode"] == 2:
                    self.on_exit = True
                    self.update_note += " · установка при выходе"
                elif not updater.installed():
                    self.update_note += (
                        " · для переносной копии откройте папку и запустите мастер после выхода"
                    )
                self.w.tray.showMessage("GGTorrent", self.update_note)
            self.w.record(self.update_note)

        if self.run(
            "updates", lambda: updater.download(repo, ip, self.e.folder, opts["channel"]), done
        ):
            self.update_note = "Проверяю GitHub Releases…"
            self.next["updates"] = time.monotonic() + 86400

    def tick(self):
        while not self.queue.empty():
            key, done, data, err = self.queue.get_nowait()
            self.pending.discard(key)
            if self.e.online and self.e.available():
                done(data, err)
            else:
                if key == "updates":
                    self.update_note = "Проверка отменена · интерфейс недоступен"
                else:
                    self.info[key] = "Проверка отменена · интерфейс недоступен"
            if self.dialog and key not in ("preview", "item"):
                self.dialog.refresh_status()
        now = time.monotonic()
        if self.e.isolated or now - self.started < 10 or not self.e.online or not self.e.available():
            return
        for r in self.e.c["feeds"]:
            if r["mode"] and now >= self.next.get(r["id"], 0) and len(self.pending) < 2:
                self.scan(r)
        opts = self.e.c["updates"]
        if opts["mode"] and opts["repo"] and not self.ready and now >= self.next.get("updates", 0):
            self.check()

    def open(self, updates=False):
        d = Control(self, updates)
        self.dialog = d
        try:
            d.exec()
        finally:
            self.dialog = None
            d.deleteLater()


class Control(QDialog):
    def __init__(self, s, updates):
        super().__init__(s.w)
        self.s = s
        self.setWindowTitle("Обновления" if updates else "RSS и автоматизация")
        self.resize(690, 370 if updates else 610)
        layout = QVBoxLayout(self)
        self.updates = updates
        form = QFormLayout()
        if updates:
            config = s.e.c["updates"]
            label(
                layout,
                "GitHub Releases · публичный репозиторий. При проверке GitHub видит ваш IP. Загружаются только сборки с подписью проекта. Канал определяет, какие версии будут предложены.",
            )
            self.repo = QLineEdit(config["repo"])
            self.repo.setPlaceholderText("owner/repo")
            self.behavior = QComboBox()
            self.behavior.addItems(
                [
                    "Только вручную",
                    "Раз в сутки · скачать и уведомить",
                    "Раз в сутки · установить при выходе",
                ]
            )
            self.behavior.setCurrentIndex(config["mode"])
            form.addRow("Репозиторий", self.repo)
            self.channel = QComboBox()
            self.channel.addItems(
                ["Только стабильные", "Стабильные и бета", "Все версии, включая альфа"]
            )
            self.channel.setCurrentIndex(updater.CHANNELS.index(config["channel"]))
            form.addRow("Канал", self.channel)
            form.addRow("Режим", self.behavior)
            layout.addLayout(form)
            self.status = label(layout, "")
            row = QHBoxLayout()
            layout.addLayout(row)
            button(row, "Сохранить", lambda: s.w.safe(self.save_updates))
            button(row, "Проверить", lambda: s.w.safe(self.check))
            self.install = button(row, "Установить при выходе", self.schedule)
            layout.addStretch()
        else:
            self.rules = QComboBox()
            layout.addWidget(self.rules)
            self.url = QLineEdit()
            self.url.setPlaceholderText("https://…")
            self.include = QLineEdit()
            self.exclude = QLineEdit()
            self.category = QLineEdit("RSS")
            self.mode = QComboBox()
            self.mode.addItems(
                ["Только просмотр", "Автоматически добавлять на паузе", "Автоматически запускать"]
            )
            self.minutes = QSpinBox()
            self.minutes.setRange(5, 1440)
            for title, field in [
                ("Лента RSS / Atom", self.url),
                ("Все слова через запятую", self.include),
                ("Исключить любое", self.exclude),
                ("Категория", self.category),
                ("Действие", self.mode),
                ("Интервал, мин", self.minutes),
            ]:
                form.addRow(title, field)
            layout.addLayout(form)
            label(
                layout,
                "Доверенные HTTPS-ленты · до 5 новых задач за проверку, включая старые записи при первом запуске. Каждый торрент получает отдельную папку. Для magnet нужен выбор файлов. При запуске пиры видят ваш IP.",
            )
            row = QHBoxLayout()
            layout.addLayout(row)
            button(row, "Сохранить", lambda: s.w.safe(self.save_rule))
            button(row, "Проверить фильтр", lambda: s.w.safe(self.preview))
            button(row, "Удалить правило", self.remove)
            self.status = label(layout, "")
            self.items = QListWidget()
            layout.addWidget(self.items, 1)
            button(layout, "Добавить выбранное…", lambda: s.w.safe(self.add_selected))
            self.rules.currentIndexChanged.connect(self.load)
            self.reload()
        button(layout, "Закрыть", self.accept)
        self.refresh_status()

    def save_updates(self):
        repo = self.repo.text().strip()
        mode = self.behavior.currentIndex()
        if repo or mode:
            updater.validate_repo(repo)
        channel = updater.CHANNELS[self.channel.currentIndex()]
        old = self.s.e.c["updates"]
        self.s.e.c["updates"] = dict(repo=repo, mode=mode, channel=channel)
        try:
            self.s.e.persist()
        except Exception:
            self.s.e.c["updates"] = old
            raise
        if old["repo"] != repo or old["channel"] != channel:
            self.s.ready = None
            self.s.next.pop("updates", None)
        self.s.on_exit = bool(mode == 2 and self.s.ready and updater.installed())
        self.s.update_note = "Настройки сохранены"
        self.refresh_status()

    def check(self):
        self.save_updates()
        self.s.check()
        self.refresh_status()

    def schedule(self):
        if not self.s.ready:
            return
        if not updater.installed():
            from PySide6.QtGui import QDesktopServices
            from PySide6.QtCore import QUrl

            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.s.ready[0].parent)))
        else:
            self.s.on_exit = not self.s.on_exit
            self.refresh_status()

    def reload(self, index=0):
        self.rules.blockSignals(True)
        self.rules.clear()
        self.rules.addItem("＋ Новая подписка")
        for n, r in enumerate(self.s.e.c["feeds"], 1):
            self.rules.addItem(
                f"{n} · {rss.urlsplit(r['url']).hostname} · {r['category']} · {r['include']}"
            )
        self.rules.setCurrentIndex(index)
        self.rules.blockSignals(False)
        self.load()

    def load(self, *args):
        i = self.rules.currentIndex()
        self.items.clear()
        r = self.s.e.c["feeds"][i - 1] if i else {}
        for key in ("url", "include", "exclude", "category"):
            getattr(self, key).setText(r.get(key, "RSS" if key == "category" else ""))
        self.mode.setCurrentIndex(r.get("mode", 0))
        self.minutes.setValue(r.get("minutes", 30))
        self.refresh_status()

    def rule(self):
        i = self.rules.currentIndex()
        r = {k: getattr(self, k).text().strip() for k in ("url", "include", "exclude", "category")}
        u = rss.urlsplit(r["url"])
        if (
            u.scheme != "https"
            or not u.hostname
            or u.username is not None
            or u.port not in (443, None)
        ):
            raise ValueError("Нужна HTTPS-лента без логина и пароля")
        return dict(
            r,
            mode=self.mode.currentIndex(),
            minutes=self.minutes.value(),
            id=self.s.e.c["feeds"][i - 1]["id"] if i else uuid.uuid4().hex,
        )

    def save_rule(self):
        r = self.rule()
        i = self.rules.currentIndex()
        rules = self.s.e.c["feeds"]
        if i:
            rules[i - 1] = r
        elif len(rules) < 30:
            rules.append(r)
            i = len(rules)
        else:
            raise ValueError("До 30 подписок")
        self.s.e.persist()
        self.s.next.pop(r["id"], None)
        self.s.info[r["id"]] = "Правило сохранено"
        self.reload(i)
        return r

    def preview(self):
        r = self.rule()
        key = r["id"]
        ip = self.s.e.c["bind"]

        def done(rows, error):
            if self.s.dialog is not self:
                return
            self.items.clear()
            self.preview_rows = rows or []
            for _, title, _ in self.preview_rows:
                self.items.addItem(title)
            self.status.setText(
                "Ошибка · " + error if error else f"Совпадений · {len(self.preview_rows)}"
            )

        if self.s.run("preview", lambda: rss.fetch(r, ip, set(), True), done):
            self.status.setText("Проверяю без сохранения…")

    def add_selected(self):
        i = self.items.currentRow()
        if i < 0:
            return
        src = self.preview_rows[i][2]
        if src.lower().startswith("magnet:?"):
            self.s.w.sources([src], self.category.text().strip())
            return
        ip = self.s.e.c["bind"]

        def done(data, error):
            if self.s.dialog is not self:
                return
            if error:
                self.status.setText("Ошибка загрузки .torrent")
                return
            import tempfile
            from pathlib import Path

            with tempfile.TemporaryDirectory() as folder:
                f = Path(folder) / "item.torrent"
                f.write_bytes(data)
                self.s.w.sources([str(f)], self.category.text().strip())

        self.s.run("item", lambda: rss.https(src, 16 * rss.MIB, ip), done)

    def remove(self):
        i = self.rules.currentIndex()
        if (
            i
            and QMessageBox.question(
                self, "RSS", "Удалить правило? Уже добавленные задачи сохранятся."
            )
            == QMessageBox.Yes
        ):
            self.s.e.c["feeds"].pop(i - 1)
            self.s.e.persist()
            self.reload()

    def refresh_status(self):
        if self.updates:
            self.status.setText(self.s.update_note)
            self.install.setEnabled(bool(self.s.ready))
            self.install.setText(
                ("Отменить установку" if self.s.on_exit else "Установить при выходе")
                if updater.installed()
                else "Открыть папку"
            )
        elif not self.items.count() and "preview" not in self.s.pending:
            i = self.rules.currentIndex()
            key = self.s.e.c["feeds"][i - 1]["id"] if i else ""
            self.status.setText(self.s.info.get(key, ""))
