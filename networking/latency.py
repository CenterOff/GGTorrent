import ctypes as ct
import socket, threading, time, statistics
from collections import deque
import psutil

HOSTS = ("1.1.1.1", "8.8.8.8")
GAMES = {"cs2.exe", "tslgame.exe", "dota2.exe"}


def running_games():
    try:
        return {
            p.info["name"].lower()
            for p in psutil.process_iter(["name"])
            if p.info.get("name") and p.info["name"].lower() in GAMES
        }
    except (OSError, psutil.Error):
        return None


def gateway_ms(ip):
    api = ct.WinDLL("iphlpapi")
    src = int.from_bytes(socket.inet_aton(ip), "little") if ip else 0
    route = (ct.c_uint32 * 14)()
    if api.GetBestRoute(0x01010101, ct.c_uint32(src), route) or not route[3]:
        return None
    api.IcmpCreateFile.restype = ct.c_void_p
    h = ct.c_void_p(api.IcmpCreateFile())
    if not h.value or h.value == ct.c_void_p(-1).value:
        return None
    try:
        buf = ct.create_string_buffer(256)
        if api.IcmpSendEcho2Ex(
            h,
            None,
            None,
            None,
            ct.c_uint32(src),
            ct.c_uint32(route[3]),
            b"GG",
            2,
            None,
            buf,
            len(buf),
            600,
        ):
            if not int.from_bytes(buf.raw[4:8], "little"):
                return int.from_bytes(buf.raw[8:12], "little")
    finally:
        api.IcmpCloseHandle(h)


def tcp_ms(host, ip):
    start = time.perf_counter()
    with socket.create_connection(
        (host, 443), timeout=0.85, source_address=(ip, 0) if ip else None
    ):
        return round((time.perf_counter() - start) * 1000, 1)


def probe(ip):
    values = [None] * 3

    def run(i):
        try:
            values[i] = tcp_ms(HOSTS[i], ip) if i < 2 else gateway_ms(ip)
        except (OSError, AttributeError, ValueError):
            pass

    workers = [threading.Thread(target=run, args=(i,), daemon=True) for i in range(3)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()
    return tuple(values)


def jitter(series):
    return (
        statistics.median(abs(a - b) for a, b in zip(series, series[1:]))
        if len(series) > 1
        else None
    )


class Paths:
    def __init__(self):
        self.base = [None] * 3
        self.initial = [[] for _ in self.base]
        self.series = [deque(maxlen=6) for _ in self.base]
        self.last = (None,) * 3
        self.spread = [None] * 3
        self.rise = None
        self.high = 0
        self.good = 0
        self.scale = 1.0
        self.learned = 1.0
        self.misses = 0

    def observe(self, values, threshold):
        self.last = values
        increases = []
        for i, v in enumerate(values):
            history = self.series[i]
            if v is None:
                history.clear()
                self.spread[i] = None
                continue
            history.append(v)
            self.spread[i] = jitter(list(history))
            base = self.base[i]
            if len(self.initial[i]) < 3:
                self.initial[i].append(v)
                self.base[i] = statistics.median(self.initial[i])
                if len(self.initial[i]) < 3:
                    continue
            else:
                self.base[i] = min(statistics.median(history), base + 0.1)
            increases.append((i, v - self.base[i], self.spread[i] or 0))
        remote = [delta for i, delta, j in increases if i < 2]
        self.rise = statistics.median(remote) if remote else None
        if not increases:
            self.misses = self.misses + 1 if all(v is None for v in values) else 0
            self.high = self.good = 0
            return
        self.misses = 0

        bad = sum(
            delta > threshold or (j > threshold and delta > threshold * 0.5)
            for i, delta, j in increases
        )
        local = any(i == 2 and delta > threshold for i, delta, j in increases)
        congested = local or bad >= min(2, len(remote) or 1)
        if congested:
            self.high += 1
            self.good = 0
            if self.high >= 2:
                self.scale = max(0.1, self.scale * 0.75)
                self.learned = max(0.1, min(self.learned, self.scale * 1.12))
                self.high = 0
        else:
            self.high = 0
            if remote and self.rise < threshold * 0.55:
                self.good += 1
                if self.good >= 3:
                    self.learned = min(1.0, self.learned + 0.01)
                    self.scale = min(self.learned, self.scale + 0.035)
            else:
                self.good = 0
