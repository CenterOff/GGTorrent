import threading
from networking import latency
import psutil
from collections import deque


def counters(ip):
    allowed = None
    if ip:
        allowed = {
            n
            for n, entries in psutil.net_if_addrs().items()
            if any(a.address == ip for a in entries)
        }
    return {
        n: (s.bytes_recv, s.bytes_sent)
        for n, s in psutil.net_io_counters(pernic=True).items()
        if (allowed is None or n in allowed) and not n.lower().startswith("loopback")
    }


class Governor:
    def __init__(self, isolated=False):
        self.isolated = isolated
        self.prev = None
        self.last = 0
        self.external = [0.0, 0.0]
        self.profile = None
        self.note = ""
        self.active = False
        self.hold = False
        self.games = set()
        self.pending = deque()
        self.scan = None
        self.next_scan = 0
        self.reset_paths()

    def reset_paths(self):
        self.paths = latency.Paths()
        self.rtt = self.baseline = None
        self.scale = 1.0
        self.busy = None
        self.next_probe = 0
        self.samples = deque()

    def mode(self, c, now):
        if not c["game_auto"]:
            self.games.clear()
            self.pending = deque()
            self.next_scan = 0
        else:
            while self.pending:
                result = self.pending.popleft()
                if result is not None:
                    self.games = result
            if (
                not self.isolated
                and now >= self.next_scan
                and not (self.scan and self.scan.is_alive())
            ):

                def scan(q):
                    q.append(latency.running_games())

                self.scan = threading.Thread(target=scan, args=(self.pending,), daemon=True)
                self.scan.start()
                self.next_scan = now + 3
        return c["game_profile"] + 1 if c["gaming"] or self.games.intersection(latency.GAMES) else 0

    def update(self, c, rates, online, traffic, now):
        mode = self.mode(c, now) if online else 0
        profile = (
            c["share"],
            mode,
            c["bind"],
            online,
            c["line_down"],
            c["line_up"],
            c["latency_ms"],
        )
        if profile != self.profile:
            self.reset_paths()
            self.started = now
            self.prev = None
            self.external = [0.0, 0.0]
            self.profile = profile
        self.hold = mode == 3
        self.active = online and bool(c["share"] or mode)
        self.note = ""
        if not self.active:
            return rates
        if self.hold:
            self.note = "Игровой режим"
            return rates
        notes = []
        if mode:
            while self.samples:
                values = self.samples.popleft()
                self.paths.observe(values, c["latency_ms"] * (0.6 if mode == 2 else 1))
                self.rtt = self.baseline = None
                for i in (0, 1, 2):
                    if values[i] is not None:
                        self.rtt, self.baseline = values[i], self.paths.base[i]
                        break
            if (
                not self.isolated
                and now >= self.next_probe
                and not (self.busy and self.busy.is_alive())
            ):

                def measure(ip, q):
                    q.append(latency.probe(ip))

                self.busy = threading.Thread(
                    target=measure, args=(c["bind"], self.samples), daemon=True
                )
                self.busy.start()
                self.next_probe = now + 2

            ramp = min(1.0, 0.3 + max(0.0, now - self.started - 4) * 0.07)
            self.scale = min(self.paths.scale, ramp) * (0.65 if mode == 2 else 1.0)
            if self.paths.misses >= 3:
                self.scale = min(self.scale, 0.5)

            notes.append("Игровой режим")
        if c["share"] and now - self.last >= 0.85:
            try:
                current = counters(c["bind"])
            except (OSError, psutil.Error):
                current = {}
            if self.prev and current and now - self.last < 6:
                old, prior = self.prev
                for i in range(2):
                    total = max(
                        (current[n][i] - old[n][i] for n in current.keys() & old.keys()), default=0
                    )
                    other = max(0, total - max(0, traffic[i] - prior[i])) / (now - self.last)
                    self.external[i] = max(other, 0.72 * self.external[i])
            else:
                self.external = [0.0, 0.0]
            self.prev = current, traffic
            self.last = now
        if c["share"]:
            notes.append("Авто" if self.prev and self.prev[0] else "Нет счётчиков")
        self.note = " · ".join(notes)
        out = {}
        for i, k in enumerate(("down", "up")):
            key = k + "load_rate_limit"
            line = c["line_" + k] * 125000
            budget = line * (1 - c["reserve_pct"] / 100)
            ceiling = min(rates[key] or line, budget)
            out[key] = max(
                1, int(min(ceiling, max(line * 0.01, budget - self.external[i])) * self.scale)
            )
        return out


class Rotation:
    def __init__(self):
        self.since = {}
        self.until = {}

    def order(self, jobs, status, seconds, now, slow_kib=0):
        if not seconds:
            self.since.clear()
            self.until.clear()
            return list(status)
        for k in set(self.since) | set(self.until):
            if k not in status:
                self.since.pop(k, None)
                self.until.pop(k, None)
        for k, s in status.items():
            j = jobs[k]
            if (
                j["paused"]
                or j["force"]
                or s.is_finished
                or s.download_payload_rate > slow_kib * 1024
                or int(s.state) not in (2, 3)
            ):
                self.since.pop(k, None)
                self.until.pop(k, None)
            elif self.until.get(k, 0) > now:
                continue
            elif s.paused:
                self.since.pop(k, None)
            elif now - self.since.setdefault(k, now) >= seconds:
                self.until[k] = now + seconds
                self.since.pop(k, None)

        return sorted(
            status,
            key=lambda k: (
                self.until.get(k, 0) > now,
                -bool(status[k].download_payload_rate),
                -bool(status[k].num_seeds),
            ),
        )
