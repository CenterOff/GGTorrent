import http.client, os, threading, time, statistics, socket, ssl
from dataclasses import dataclass
from networking import latency

MIB = 1024**2
BUDGET = 380 * MIB
SECONDS = 6
HOST = "speed.cloudflare.com"


@dataclass
class Reading:
    mbps: float
    stable: bool
    points: list
    latency: tuple
    jitter: float | None


def summarize(records, elapsed, paths, workers):
    stop = max((end for start, end, n in records), default=0)
    if stop <= 0:
        raise OSError("Нет подтверждённых данных")
    warm = 1 if stop >= 2 else 0
    size = 0.5

    def rate(a, b):
        return (
            sum(
                n * max(0, min(b, end) - max(a, start)) / (end - start)
                for start, end, n in records
                if end > start
            )
            * 8
            / (b - a)
            / 1e6
        )

    points = [
        rate(warm + i * size, warm + (i + 1) * size) for i in range(int((stop - warm) / size))
    ]

    samples = points
    if len(points) >= 8 and points[0] < points[1] < points[2]:
        baseline = statistics.median(points[len(points) // 2 :])
        start = 0
        while start < len(points) // 2 and points[start] < 0.75 * baseline:
            start += 1
        samples = points[start:]
    result = statistics.median(samples) if samples else rate(warm, stop)
    clean = sorted(samples)[1:-1] if len(samples) >= 6 else samples
    if result < 0.01 or result > 17000:
        raise OSError("Нет подтверждённых данных")
    stable = (
        workers >= 4
        and len(samples) >= 6
        and statistics.pstdev(clean) < result * 0.18
        and stop >= elapsed - 0.8
        and min(samples) > result * 0.35
        and max(samples) < result * 1.8
    )
    medians = tuple(
        statistics.median(col) if col else None
        for col in ([x[i] for x in paths if x[i] is not None] for i in range(3))
    )
    seq = [x[0] for x in paths if x[0] is not None]
    return Reading(round(result, 2), stable, points, medians, latency.jitter(seq))


@dataclass(frozen=True)
class Server:
    name: str
    host: str
    down: str
    up: str


CLOUD = Server("Cloudflare", HOST, "/__down", "/__up")
MOSCOW = Server("HOSTKEY · Moscow", "spd-rudp.hostkey.ru", "/garbage", "/empty")
FRANKFURT = Server(
    "Clouvider · Frankfurt",
    "fra.speedtest.clouvider.net",
    "/backend/garbage.php",
    "/backend/empty.php",
)
SERVERS = (MOSCOW, CLOUD, FRANKFURT)


def transfer(conn, up, n, payload, server=CLOUD, received_chunk=None):
    headers = {
        "Cache-Control": "no-cache",
        "Accept-Encoding": "identity",
        "Content-Type": "application/octet-stream",
    }
    url = server.up
    if not up:
        if server == CLOUD:
            url = f"{server.down}?bytes={n}"
        else:
            if n % MIB:
                raise ValueError("Некорректный размер блока")
            url = f"{server.down}?ckSize={n // MIB}&r={os.urandom(8).hex()}"
    conn.request("POST" if up else "GET", url, memoryview(payload)[:n] if up else None, headers)
    with conn.getresponse() as response:
        if response.status != 200:
            raise OSError(f"{server.name} HTTP {response.status}")
        mime = response.getheader("Content-Type", "").lower()
        if "text/html" in mime or (not up and "octet-stream" not in mime):
            raise OSError("Неожиданный ответ сервера")
        received = 0
        while chunk := response.read(65536):
            received += len(chunk)
            if received > (65536 if up else n):
                raise OSError("Неожиданный размер ответа")
            if not up and received_chunk:
                received_chunk(len(chunk))
        if not up and received != n:
            raise OSError("Неполный ответ сервера")


def select_server(ip, progress, cancelled):
    progress("Выбираем сервер…")
    done = threading.Event()
    lock = threading.Lock()
    ready = []

    def check(server):
        conn = http.client.HTTPSConnection(
            server.host, timeout=3, source_address=(ip, 0) if ip else None
        )
        try:
            if cancelled() or done.is_set():
                return
            transfer(conn, False, MIB, None, server)
            if cancelled() or done.is_set():
                return
            transfer(conn, True, MIB, os.urandom(MIB), server)
            with lock:
                if not done.is_set():
                    ready.append(server)
                    done.set()
        except (OSError, http.client.HTTPException, ValueError):
            pass
        finally:
            conn.close()

    threads = [threading.Thread(target=check, args=(s,), daemon=True) for s in SERVERS]
    deadline = time.monotonic() + 6
    for t in threads:
        t.start()
    while not done.wait(0.05):
        if cancelled() or time.monotonic() >= deadline or not any(t.is_alive() for t in threads):
            break
    with lock:
        done.set()
    if cancelled():
        raise InterruptedError("Замер отменён")
    if not ready:
        raise OSError("Серверы не подтвердили передачу. Повторите замер позже.")
    progress(("server", ready[0].name))
    return ready[0]


def connect_streams(ip, up, progress, cancelled, server=CLOUD):
    streams = 6 if server == MOSCOW else 4
    for attempt in range(2):
        ready = []
        errors = []
        lock = threading.Lock()
        closed = False
        started = time.perf_counter()

        def connect():
            conn = None
            try:
                conn = http.client.HTTPSConnection(
                    server.host, timeout=8, source_address=(ip, 0) if ip else None
                )
                conn.connect()
                conn.sock.settimeout(4)
                with lock:
                    if not closed and not cancelled():
                        ready.append(conn)
                        conn = None
            except (OSError, http.client.HTTPException, ValueError) as exc:
                with lock:
                    errors.append(exc)
            finally:
                if conn is not None:
                    conn.close()

        threads = [threading.Thread(target=connect, daemon=True) for _ in range(streams)]
        for t in threads:
            t.start()
        first = None
        last = -1
        while True:
            now = time.perf_counter() - started
            with lock:
                count = len(ready)
                if count and first is None:
                    first = now
                done = (
                    cancelled()
                    or count + len(errors) == streams
                    or now >= 9
                    or (count and now - first >= 0.8)
                )
                if done:
                    closed = True
            if int(now) != last or done:
                progress(("connect", up, attempt + 1, count, int(now), streams))
                last = int(now)
            if done:
                break
            time.sleep(0.05)
        if cancelled():
            for conn in ready:
                conn.close()
            raise InterruptedError("Замер отменён")
        if ready:
            return ready
        if any(isinstance(exc, ssl.SSLCertVerificationError) for exc in errors):
            raise OSError("Не удалось проверить сертификат сервера.")
        if attempt or any(t.is_alive() for t in threads):
            break
        time.sleep(0.35)
    raise OSError("Сервер не ответил. Проверьте подключение и повторите замер.")


def phase(ip, up, progress, cancelled, server=CLOUD):
    payload = os.urandom(4 * MIB) if up else None
    lock = threading.Lock()
    finish = threading.Event()
    connections = connect_streams(ip, up, progress, cancelled, server)
    progress("Измеряю отдачу…" if up else "Измеряю приём…")
    started = time.perf_counter()
    remaining = BUDGET
    records = []
    paths = []
    success = set()
    errors = []

    def elapsed():
        return time.perf_counter() - started

    def worker(i, conn):
        nonlocal remaining
        try:
            n = MIB

            def incoming(count):
                nonlocal a
                b = elapsed()
                with lock:
                    records.append((a, b, count))
                a = b

            while not finish.is_set() and elapsed() < SECONDS and not cancelled():
                with lock:
                    size = min(remaining, n)
                    if size <= 0:
                        break
                    remaining -= size
                a = elapsed()
                transfer(conn, up, size, payload, server, None if up else incoming)
                b = elapsed()
                with lock:
                    if up:
                        records.append((a, b, size))
                    success.add(i)
                if not up:
                    n = min(8 * MIB, 2 * n)
                if up and server == CLOUD:
                    n = max(256 * 1024, min(4 * MIB, int(size * 0.45 / max(0.001, b - a))))
        except (OSError, http.client.HTTPException, ValueError) as exc:
            if not finish.is_set():
                errors.append(str(exc))
        finally:
            conn.close()

    def sample():
        while not finish.is_set():
            paths.append(latency.probe(ip))
            if finish.wait(0.45):
                break

    workers = [
        threading.Thread(target=worker, args=(i, c), daemon=True) for i, c in enumerate(connections)
    ]
    for thread in workers:
        thread.start()
    observer = threading.Thread(target=sample, daemon=True)
    observer.start()
    try:
        mark = total = 0
        while any(w.is_alive() for w in workers) and elapsed() < SECONDS:
            if cancelled():
                raise InterruptedError("Замер отменён")
            t = elapsed()
            if t - mark >= 0.5:
                with lock:
                    now = sum(n for a, b, n in records)
                progress(("point", up, round((now - total) * 8 / (t - mark) / 1e6, 1), t))
                mark, total = t, now
            time.sleep(0.045)
        end = elapsed()
    finally:
        finish.set()
        for conn in connections:
            s = conn.sock
            if s:
                try:
                    s.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
        deadline = time.monotonic() + 2.3
        for w in workers:
            w.join(max(0, deadline - time.monotonic()))
        observer.join(0.95)
    if cancelled():
        raise InterruptedError("Замер отменён")
    if not records or not success:
        if errors and "timed out" in errors[0]:
            raise OSError("Сервер не ответил. Проверьте подключение и повторите замер.")
        raise OSError(errors[0] if errors else "Нет подтверждённых данных")
    if any(w.is_alive() for w in workers):
        raise TimeoutError("Превышено время замера")
    if errors and len(success) < 2:
        raise OSError("Недостаточно данных для замера")
    return summarize(records, end, paths, len(success) if not errors else 0)


def measure(ip="", progress=lambda text: None, cancelled=lambda: False):
    if cancelled():
        raise InterruptedError("Замер отменён")
    progress("Задержка до нагрузки")
    idle = []
    for _ in range(4):
        if cancelled():
            raise InterruptedError("Замер отменён")
        idle.append(latency.probe(ip))
        progress(("idle", tuple(idle)))
        time.sleep(0.2)
    server = select_server(ip, progress, cancelled)
    down = phase(ip, False, progress, cancelled, server)
    progress(("down", idle, down))
    for _ in range(6):
        if cancelled():
            raise InterruptedError("Замер отменён")
        time.sleep(0.1)
    up = phase(ip, True, progress, cancelled, server)
    progress(("report", idle, down, up))
    return down.mbps, up.mbps
