import ctypes
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import time

SIDE = 64
PIXELS = SIDE * SIDE * 4
SKIP = re.compile(
    r"unins|uninst|redist|vcredist|dxsetup|directx|dotnet|crash|helper|reporter|anticheat|battleye|prereq|updater|diagnostic|supporttool|benchmark|7z[sax]?\.exe|unarc|autorun\.inf",
    re.I,
)
INSTALL = re.compile(r"^(?:setup|install|installer|autorun|установ|инстал)", re.I)


def rank(rel, title):
    p = Path(rel)
    ext = p.suffix.lower()
    if ext not in (".exe", ".ico") or SKIP.search(str(p)):
        return None
    stem = p.stem.casefold()
    name = re.sub(r"[\W_]+", "", stem)
    match = len(name) >= 3 and name in re.sub(r"[\W_]+", "", title.casefold())
    if INSTALL.search(stem):
        score = 35 if ext == ".exe" else 24
    elif ext == ".exe":
        score = 100 if match else 72
        if "shipping" in stem:
            score += 12
        if "launcher" in stem:
            score -= 10
    else:
        score = 90 if match else 65 if stem in ("app", "game", "icon", "logo", "main") else 44
    return (-score, len(p.parts), len(stem), rel.casefold())


def candidates(ti):
    files = ti.layout()
    title = ti.name()
    choices = []
    if files.num_files() > 30000:
        return ()
    for i in range(files.num_files()):
        rel = files.file_path(i)
        if not rel.lower().endswith((".exe", ".ico")):
            continue
        if files.file_flags(i) & (files.flag_pad_file | files.flag_symlink):
            continue
        size = files.file_size(i)
        if size <= 0 or (rel.lower().endswith(".ico") and size > 4194304):
            continue
        key = rank(rel, title)
        if key is not None:
            choices.append((key, i, rel, size))
    return tuple((i, rel, size) for _, i, rel, size in sorted(choices)[:96])


def local_file(root, rel, size):
    base = Path(root)
    path = Path(rel)
    if (
        not base.is_absolute()
        or base.drive.startswith("\\")
        or path.anchor
        or not path.parts
        or len(path.parts) > 64
    ):
        return
    if any(
        x in (".", "..") or ":" in x or x.endswith((".", " ")) or Path(x).is_reserved()
        for x in path.parts
    ):
        return
    if ctypes.windll.kernel32.GetDriveTypeW(base.anchor) not in (2, 3, 6):
        return
    target = base / path
    try:
        for folder in reversed(target.parents):
            if folder.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                return
        info = target.lstat()
        if info.st_file_attributes & (
            stat.FILE_ATTRIBUTE_REPARSE_POINT | stat.FILE_ATTRIBUTE_OFFLINE
        ):
            return
        if info.st_nlink != 1 or not stat.S_ISREG(info.st_mode) or info.st_size != size:
            return
        return (str(target), info.st_mtime_ns, info.st_size)
    except (OSError, ValueError):
        return


def pixels(path):
    from PySide6.QtGui import QImage

    handle = ctypes.c_void_p()
    extract = ctypes.windll.shell32.ExtractIconExW
    extract.argtypes = [
        ctypes.c_wchar_p,
        ctypes.c_int,
        ctypes.POINTER(ctypes.c_void_p),
        ctypes.c_void_p,
        ctypes.c_uint,
    ]
    if extract(path, 0, ctypes.byref(handle), None, 1) != 1 or not handle.value:
        return
    try:
        image = QImage.fromHICON(handle.value)
        if image.isNull():
            return
        from PySide6.QtCore import Qt

        rgba = image.scaled(
            SIDE, SIDE, Qt.IgnoreAspectRatio, Qt.SmoothTransformation
        ).convertToFormat(QImage.Format_RGBA8888)
        data = bytes(rgba.constBits())
        if len(data) == PIXELS and any(data[3::4]):
            return data
    finally:
        ctypes.windll.user32.DestroyIcon(handle)


def shared_pixels(path):
    data = pixels(path)
    if data:
        return data
    import tempfile, shutil

    try:
        if os.path.getsize(path) > 128 * 1024 * 1024:
            return
        with tempfile.TemporaryDirectory(prefix="gg-icon-") as folder:
            copy = Path(folder) / "resource.bin"
            with open(path, "rb") as src, copy.open("xb") as out:
                shutil.copyfileobj(src, out, 1024 * 1024)
            return pixels(str(copy))
    except OSError:
        return


def worker():
    import msvcrt

    def pipe(n, mode):
        get = ctypes.windll.kernel32.GetStdHandle
        get.restype = ctypes.c_void_p
        return os.fdopen(
            msvcrt.open_osfhandle(
                get(n), os.O_BINARY | (os.O_RDONLY if mode == "rb" else os.O_WRONLY)
            ),
            mode,
        )

    paths = json.loads(pipe(-10, "rb").read(1048576))
    for path in paths[:8]:
        if not path.lower().endswith((".exe", ".ico")):
            continue
        data = shared_pixels(path)
        if data:
            with pipe(-11, "wb") as out:
                out.write(data)
            break


def extract(paths):
    if not paths:
        return
    args = [sys.executable]
    if not getattr(sys, "frozen", False):
        args += ["-I", str(Path(__file__).resolve())]
    try:
        p = subprocess.run(
            args + ["--icon-worker"],
            input=json.dumps(paths).encode(),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=6,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        if p.returncode == 0 and len(p.stdout) == PIXELS:
            return p.stdout
    except (OSError, subprocess.TimeoutExpired):
        pass


if __name__ == "__main__" and sys.argv[1:] == ["--icon-worker"]:
    worker()


def probe(handle, root, choices, previous):
    if choices is None:
        ti = handle.torrent_file()
        if ti is None:
            return None, (), None
        choices = candidates(ti)
    if not choices:
        return choices, (), None
    progress = handle.file_progress(handle.piece_granularity)
    priority = handle.get_file_priorities()
    ready = []
    for i, rel, size in choices:
        if not priority[i] or progress[i] != size:
            continue
        item = local_file(root, rel, size)
        if item:
            ready.append(item)
        if len(ready) == 8:
            break
    signature = tuple(ready)
    data = None if signature == previous else extract([item[0] for item in ready])
    return choices, signature, data


class Cache:
    def __init__(self):
        from concurrent.futures import ThreadPoolExecutor

        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="task-icon")
        self.pending = {}
        self.entries = {}
        self.icons = {}
        self.active = set()

    def discard(self, key):
        self.active.discard(key)
        self.entries.pop(key, None)
        self.icons.pop(key, None)
        future = self.pending.pop(key, None)
        if future:
            future.cancel()

    def update(self, engine, status):
        from PySide6.QtGui import QIcon, QImage, QPixmap

        now = time.monotonic()
        for key in self.entries.keys() - status.keys():
            self.discard(key)
        for key, (s, state) in status.items():
            job = engine.jobs[key]
            if not s.has_metadata or job["review"] or job.get("moving") or int(s.state) in (1, 7):
                if key in self.entries:
                    self.discard(key)
                continue
            root = s.save_path
            if key in self.entries and self.entries[key][0] != root:
                self.discard(key)
            _, due, choices, previous = self.entries.get(key, (root, 0, None, ()))
            if not s.paused and not s.is_finished:
                if key not in self.active:
                    due = 0
                self.active.add(key)
            elif key in self.active:
                self.active.discard(key)
                due = 0
            future = self.pending.get(key)
            if future:
                if not future.done():
                    continue
                del self.pending[key]
                try:
                    choices, signature, data = future.result()
                except Exception:
                    self.entries[key] = (root, now + 30, choices, previous)
                    continue
                if signature != previous:
                    self.icons.pop(key, None)
                    if data:
                        image = QImage(data, SIDE, SIDE, SIDE * 4, QImage.Format_RGBA8888)
                        self.icons[key] = QIcon(QPixmap.fromImage(image.copy()))
                    elif signature:
                        engine.icon_first.failed(key, root, signature)
                    previous = signature
                delay = 45 if s.is_finished or s.paused else 4
                self.entries[key] = (root, now + delay, choices, previous)
                continue
            if key in engine.icon_first.ready:
                due = 0
            if choices == () or now < due or len(self.pending) >= 8:
                continue
            engine.icon_first.ready.discard(key)
            self.entries[key] = (root, now, choices, previous)
            self.pending[key] = self.pool.submit(
                probe, engine.handles[key], root, choices, previous
            )

    def close(self):
        self.pool.shutdown(wait=False, cancel_futures=True)


class First:
    def __init__(self):
        self.targets = {}
        self.boost = {}
        self.saving = {}
        self.rejected = {}
        self.ready = set()

    def release(self, k, h):
        old = self.boost.pop(k, None)
        if old:
            for n in old:
                h.reset_piece_deadline(n)
            h.prioritize_pieces(list(old.items()))
        self.targets.pop(k, None)

    def removed(self, k):
        self.targets.pop(k, None)
        self.boost.pop(k, None)
        self.saving.pop(k, None)
        self.rejected.pop(k, None)
        self.ready.discard(k)

    def snapshot(self, k):
        self.saving[k] = self.boost.get(k, {}).copy()

    def clean_snapshot(self, k, params):
        old = self.saving.pop(k, {})
        if not old:
            return
        pieces = params.piece_priorities
        for i, value in old.items():
            if i < len(pieces) and pieces[i] == 7:
                pieces[i] = value
        params.piece_priorities = pieces

    def choose(self, k, h):
        ti = h.torrent_file()
        if not ti:
            return
        options = candidates(ti)
        if not options:
            return
        selected = h.get_file_priorities()
        excluded = self.rejected.get(k, set())

        for i, rel, size in sorted(options, key=lambda item: item[2] > 32 * 1024 * 1024):
            if not selected[i] or str(Path(rel)) in excluded:
                continue
            start = ti.map_file(i, 0, 1).piece
            end = ti.map_file(i, size - 1, 1).piece
            return (i, rel, size, start, end)

    def update(self, k, h, active):
        if not active:
            if k in self.targets:
                self.release(k, h)
            return
        if k not in self.targets:
            self.targets[k] = self.choose(k, h)
        target = self.targets[k]
        if not target:
            return
        i, rel, size, start, end = target
        if h.file_progress(h.piece_granularity)[i] == size:
            self.release(k, h)
            self.targets[k] = None
            if size > 128 * 1024 * 1024:
                h.flush_cache()
            self.ready.add(k)
            return

        if k in self.boost and not all(h.have_piece(n) for n in self.boost[k]):
            return
        if k in self.boost:
            start = max(self.boost[k]) + 1
            self.release(k, h)
        if start > end:
            return
        pieces = h.get_piece_priorities() if end - start >= 16 else None
        have = h.status(h.query_pieces).pieces if end - start >= 128 else None
        old = {}
        for n in range(start, end + 1):
            value = pieces[n] if pieces is not None else h.piece_priority(n)
            if value > 0 and not (have[n] if have else h.have_piece(n)):
                old[n] = value
                if len(old) == 128:
                    break
        self.targets[k] = (i, rel, size, start, end) if old else None
        if old:
            h.prioritize_pieces([(n, 7) for n in old])
            self.boost[k] = old
            for order, n in enumerate(old):
                h.set_piece_deadline(n, order * 100)

    def failed(self, k, root, signature):
        rejected = self.rejected.setdefault(k, set())
        if len(rejected) >= 8:
            return
        for path, _, _ in signature:
            rejected.add(str(Path(path).relative_to(root)))
        if self.targets.get(k) is None:
            self.targets.pop(k, None)
