import ctypes, os, stat, time
from ctypes import wintypes as wt
from pathlib import Path
from functools import lru_cache


@lru_cache(maxsize=32)
def physical(drive):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, wt.LPVOID, wt.DWORD, wt.DWORD, wt.HANDLE]
    create.restype = wt.HANDLE
    h = create("\\\\.\\" + drive, 0, 7, None, 3, 0, None)
    if h == wt.HANDLE(-1).value:
        return None
    try:
        buf = ctypes.create_string_buffer(4096)
        size = wt.DWORD()
        ok = kernel.DeviceIoControl(
            wt.HANDLE(h), 0x560000, None, 0, buf, len(buf), ctypes.byref(size), None
        )
        n = int.from_bytes(buf.raw[:4], "little")
        if not ok or not n or size.value < 8 + 24 * n:
            return None
        return frozenset(
            int.from_bytes(buf.raw[i : i + 4], "little") for i in range(8, 8 + 24 * n, 24)
        )
    finally:
        kernel.CloseHandle(wt.HANDLE(h))


class Checks:
    def __init__(self):
        self.waiting = []
        self.active = {}

    def request(self, k):
        if k not in self.active and k not in self.waiting:
            self.waiting.append(k)

    def discard(self, k):
        if k in self.waiting:
            self.waiting.remove(k)
        self.active.pop(k, None)

    def tick(self, e):
        from core import F, inspect_files

        for k in list(self.waiting):
            if k not in e.handles:
                self.discard(k)
                continue
            h = e.handles[k]
            s = h.status()
            disks = physical(Path(s.save_path).drive)
            if self.active and (not disks or any(not v or disks & v for v in self.active.values())):
                continue
            self.waiting.remove(k)
            try:
                if not h.torrent_file():
                    raise ValueError("Дождитесь получения метаданных")
                inspect_files(h.torrent_file(), s.save_path)
                h.clear_error()
                h.force_recheck()
                if e.jobs[k]["paused"] or e.jobs[k]["review"]:
                    h.set_flags(F.stop_when_ready)
                h.resume()
                self.active[k] = disks
                e.errors.pop(k, None)
            except Exception as exc:
                e.errors[k] = str(exc)
                e.messages.append(str(exc))


def scan(roots, files, cancel):
    if not files:
        return []
    files = sorted(files, key=lambda row: -row[1])
    first = Path(files[0][0])
    seen = set()
    matches = []
    for root in roots:
        root = Path(root)
        if not root.is_dir() or root.is_symlink() or root.is_junction():
            continue
        for here, folders, names in os.walk(root, followlinks=False):
            if cancel.is_set():
                return []
            here = Path(here)
            if here in seen:
                folders.clear()
                continue
            seen.add(here)
            folders[:] = [
                f for f in folders if not (here / f).is_junction() and not (here / f).is_symlink()
            ]
            if len(seen) > 50000:
                raise ValueError("Слишком много папок. Выберите более узкую область поиска.")
            if first.name.lower() not in {n.lower() for n in names}:
                continue
            target = here / first.name
            base = (
                target.parents[len(first.parts) - 1]
                if len(target.parts) > len(first.parts)
                else None
            )
            if base is None or base / first != target:
                continue
            try:
                for name, length in files:
                    p = base / name
                    info = p.lstat()
                    if (
                        not stat.S_ISREG(info.st_mode)
                        or info.st_size != length
                        or info.st_nlink != 1
                        or info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
                        or p.resolve() != p
                    ):
                        break
                else:
                    if base not in matches:
                        matches.append(base)
                    if len(matches) >= 50:
                        return matches
            except OSError:
                continue
    return matches
