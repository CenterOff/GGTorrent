import ctypes as c
import os, time
from pathlib import Path
import libtorrent as lt

native = c.CDLL(str(Path(__file__).with_name("lab.dll")))
native.write_window.argtypes = [c.c_int, c.c_longlong, c.c_longlong, c.c_int]
workers = native.hash_workers(os.cpu_count() or 1)
MiB = 1 << 20


def profile(n=workers):
    return dict(
        hashing_threads=n,
        checking_mem_usage=256 * n,
        max_queued_disk_bytes=MiB,
        alert_mask=1 | 8 | 64,
    )


class Controller:
    def __init__(self, session):
        self.session = session
        self.window = session.get_settings()["max_queued_disk_bytes"]
        self.last = time.monotonic(), 0
        self.rate = 0
        self.active_since = None

    def sample(self, stats):
        now = time.monotonic()
        t, prev = self.last
        if now - t < 0.45:
            return
        total = stats["net.recv_payload_bytes"]
        self.last = now, total
        self.rate = 0.5 * self.rate + 0.5 * max(0, total - prev) / (now - t)
        if total == prev:
            self.active_since = None
        elif self.active_since is None:
            self.active_since = t
        if self.window == MiB and (self.active_since is None or now - self.active_since < 2):
            return
        size = native.write_window(
            self.window,
            int(self.rate),
            stats["disk.queued_write_bytes"],
            stats["peer.num_peers_down_disk"],
        )
        if size != self.window:
            self.session.apply_settings({"max_queued_disk_bytes": size})
            self.window = size
