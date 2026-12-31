import http.client
import ipaddress
import queue
import socket
import ssl
import threading
import time
from networking import direct
from lang import tr

TARGET = "1.1.1.1"
HOST = "one.one.one.one"
COLORS = {"ok": "#009B73", "blocked": "#E44B54", "unknown": "#D99014"}
TEXT = {
    "ok": "Прямой маршрут подтверждён по HTTPS",
    "blocked": "Прямое подключение заблокировано VPN или брандмауэром",
    "unknown": "VPN обнаружен, маршрут не подтверждён",
    "checking": "Проверяем прямое подключение…",
    "missing": "Нет прямого подключения",
    "off": "VPN не обнаружен",
}


def address(source):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(4)
        if source:
            sock.bind((source, 0))
        sock.connect((TARGET, 443))
        local = sock.getsockname()[0]
        with ssl.create_default_context().wrap_socket(sock, server_hostname=HOST) as tls:
            tls.sendall(
                b"GET /cdn-cgi/trace HTTP/1.1\r\nHost: one.one.one.one\r\nConnection: close\r\n\r\n"
            )
            with http.client.HTTPResponse(tls) as response:
                response.begin()
                if response.status != 200:
                    raise ValueError()
                data = response.read(4097)
                if len(data) > 4096:
                    raise ValueError()
                values = [
                    ipaddress.ip_address(line[3:].decode("ascii"))
                    for line in data.splitlines()
                    if line.startswith(b"ip=")
                ]
                if len(values) != 1 or not values[0].is_global:
                    raise ValueError()
                return local, values[0]


def compare(path, cancel):
    try:
        route = direct.route(TARGET)
        if not route or not any(
            r.index == route[0] and (r.alias or r.description) == path.vpn
            for r in direct.adapters()
        ):
            return "unknown"
        if cancel.is_set():
            return "unknown"
        local, via = address("")
        if local != route[1] or local == path.ip or cancel.is_set():
            return "unknown"
        try:
            bound, physical = address(path.ip)
        except PermissionError as exc:
            return (
                "blocked"
                if getattr(exc, "winerror", None) == 10013 and direct.route(TARGET) == route
                else "unknown"
            )
        if bound == path.ip and via != physical and direct.route(TARGET) == route:
            return "ok"
    except (OSError, ValueError, http.client.HTTPException, RuntimeError):
        pass
    return "unknown"


class Monitor:
    def __init__(self):
        self.key = None
        self.result = "off"
        self.due = 0
        self.worker = None
        self.cancel = threading.Event()
        self.results = queue.SimpleQueue()

    def stop(self):
        self.cancel.set()

    def text(self):
        return tr(TEXT[self.result])

    def tick(self, e):
        path = e.path
        active = e.c["direct"]
        allowed = (
            active
            and path.known
            and e.c["verify_route"]
            and not e.isolated
            and e.online
            and not e.reconnecting
        )
        key = (path, allowed, active, e.c["port"])
        now = time.monotonic()
        if self.key != key:
            self.stop()
            self.key = key
            self.due = 0
            self.result = "missing" if active and not path.ip else "unknown" if path.vpn else "off"
        while not self.results.empty():
            token, result = self.results.get_nowait()
            if token is self.cancel and not token.is_set():
                self.result = result
                self.due = now + (300 if result == "ok" else 60)
        if not allowed or not path.vpn or not path.ip:
            return
        settings = e.session.get_settings()
        if (
            settings["outgoing_interfaces"] != path.ip
            or settings["listen_interfaces"] != f"{path.ip}:{e.c['port']}"
        ):
            self.stop()
            self.result = "unknown"
            self.due = 0
            return
        if now < self.due or (self.worker and self.worker.is_alive()):
            return
        self.result = "checking"
        token = self.cancel = threading.Event()

        def run():
            result = "unknown"
            try:
                result = compare(path, token)
            finally:
                self.results.put((token, result))

        self.worker = threading.Thread(target=run, daemon=True, name="route-check")
        self.worker.start()
