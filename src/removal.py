from pathlib import Path
from dataclasses import dataclass
import stat
from lang import tr
import skin
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QVBoxLayout, QLabel, QCheckBox, QDialogButtonBox, QListWidget


@dataclass(frozen=True)
class Plan:
    keys: tuple
    files: dict
    skipped: int


def preview(e, keys):
    from core import inspect_files, local_dir

    keys = tuple(dict.fromkeys(keys))
    if not keys or any(k not in e.handles for k in keys):
        raise ValueError("Список задач изменился.")
    if e.jobs.keys() - e.handles.keys():
        raise ValueError(
            "Есть недоступные задачи. Сначала восстановите их, чтобы проверить общие файлы."
        )
    targets = {}
    protected = set()
    skipped = set()
    for k, h in e.handles.items():
        ours = k in keys
        if e.jobs[k].get("moving"):
            raise ValueError("Сначала завершите перенос данных.")
        ti = h.torrent_file()
        if not ti:
            continue
        folder = Path(h.status().save_path)
        root = local_dir(folder)
        if folder != root:
            raise ValueError("Папка загрузки теперь ведёт в другое место.")
        priorities = h.get_file_priorities() if ours else []
        progress = h.file_progress() if ours else []
        received = h.status().all_time_download if ours else 0
        for i, rel, size in inspect_files(ti, root):
            path = root / rel
            if not ours:
                protected.add(path)
                continue
            try:
                info = path.lstat()
            except FileNotFoundError:
                continue
            if (
                e.jobs[k]["review"]
                or i >= len(priorities)
                or not priorities[i]
                or (size and not received and (i >= len(progress) or not progress[i]))
                or not stat.S_ISREG(info.st_mode)
                or info.st_size > size
            ):
                skipped.add(path)
                continue
            targets[path] = (root, info.st_dev, info.st_ino)
    for path in protected.intersection(targets):
        skipped.add(path)
        del targets[path]
    return Plan(keys, targets, len(skipped - targets.keys()))


def erase(plan):
    failures = []
    dirs = set()
    for path, (root, device, inode) in plan.files.items():
        try:
            if root.resolve() != root:
                raise ValueError("Изменился путь")
            cur = root
            for part in path.relative_to(root).parts:
                cur = cur / part
                info = cur.lstat()
                if info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                    raise ValueError("Обнаружена ссылка")
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_nlink != 1
                or (info.st_dev, info.st_ino) != (device, inode)
            ):
                raise ValueError("Файл изменился")
            path.unlink()
            for parent in path.parents:
                if parent == root:
                    break
                dirs.add(parent)
        except FileNotFoundError:
            pass
        except (ValueError, OSError) as exc:
            failures.append((path, str(exc)))
    for folder in sorted(dirs, key=lambda d: -len(d.parts)):
        try:
            if folder.resolve() == folder and not folder.is_junction() and not folder.is_symlink():
                folder.rmdir()
        except OSError:
            pass
    return failures


class DeleteDialog(QDialog):
    def __init__(self, parent, engine, keys):
        super().__init__(parent)
        self.e = engine
        self.keys = tuple(keys)
        self.plan = None
        self.setWindowTitle(tr("Удалить"))
        self.setMinimumWidth(520)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(12)
        title = skin.label(
            tr("Удалить задачу из списка?")
            if len(keys) == 1
            else tr("Удалить выбранные задачи из списка ({count})?").format(count=len(keys)),
            "sectionTitle",
        )
        title.setWordWrap(True)
        layout.addWidget(title)
        names = QLabel()
        names.setObjectName("pathList")
        names.setProperty("literal", True)
        names.setTextFormat(Qt.PlainText)
        names.setWordWrap(True)
        names.setText(
            "\n".join(
                (engine.jobs[k]["alias"] or engine.handles[k].status().name or "Magnet")[:100]
                for k in keys[:3]
            )
            + ("\n…" if len(keys) > 3 else "")
        )
        layout.addWidget(names)
        self.check = QCheckBox(tr("Безвозвратно удалить скачанные файлы с диска"))
        if engine.c.get("remember_history"):
            hint = skin.label(
                tr("Название останется в локальной истории загрузок (Ctrl+H)."), "sub"
            )
            hint.setWordWrap(True)
            layout.addWidget(hint)
        layout.addWidget(self.check)
        self.note = QLabel(tr("Файлы останутся на диске."))
        self.note.setWordWrap(True)
        self.note.setTextFormat(Qt.PlainText)
        layout.addWidget(self.note)
        self.paths = QListWidget()
        self.paths.setAccessibleName(tr("Файлы для удаления"))
        self.paths.setMaximumHeight(175)
        self.paths.setTextElideMode(Qt.ElideLeft)
        self.paths.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.paths.hide()
        layout.addWidget(self.paths)
        box = QDialogButtonBox(QDialogButtonBox.Cancel)
        cancel = box.button(QDialogButtonBox.Cancel)
        cancel.setText(tr("Отмена"))
        self.confirm = box.addButton(tr("Убрать из списка"), QDialogButtonBox.DestructiveRole)
        self.confirm.setObjectName("danger")
        self.confirm.setAutoDefault(False)
        cancel.setDefault(True)
        cancel.setFocus()
        self.confirm.clicked.connect(self.accept)
        box.rejected.connect(self.reject)
        self.check.toggled.connect(self.changed)
        layout.addWidget(box)

    def changed(self, checked):
        self.plan = None
        self.paths.clear()
        self.paths.hide()
        self.confirm.setEnabled(not checked)
        self.confirm.setText(tr("Убрать из списка"))
        skin.tint(self.note, skin.INK["error" if checked else "up"])
        self.note.setText(tr("Файлы останутся на диске."))
        if checked:
            try:
                plan = preview(self.e, self.keys)
            except Exception as exc:
                self.note.setText(tr("Удаление файлов недоступно.") + " " + tr(str(exc)))
                self.adjustSize()
                return
            self.plan = plan
            self.paths.addItems([str(p) for p in plan.files])
            for i, path in enumerate(plan.files):
                self.paths.item(i).setToolTip(str(path))
            self.paths.setMaximumHeight(min(175, 36 * len(plan.files) + 22))
            self.paths.setVisible(bool(plan.files))
            if plan.files:
                self.confirm.setText(tr("Удалить файлы"))
            message = (
                tr("Без корзины · {count}").format(count=len(plan.files))
                if plan.files
                else tr("Нет файлов для удаления. Задачи будут убраны из списка.")
            )
            if plan.skipped:
                message += "  " + tr("Общие и пропущенные останутся на диске ({count}).").format(
                    count=plan.skipped
                )
            self.note.setText(message)
            self.confirm.setEnabled(True)
        self.adjustSize()

    def accept(self):
        if self.confirm.isEnabled():
            super().accept()
