import datetime, html, http.server, ipaddress, queue, secrets, ssl, tempfile, threading, time
from pathlib import Path
from urllib.parse import parse_qs


def tls(ip):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "GGTorrent")])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=5))
        .not_valid_after(now + datetime.timedelta(hours=9))
        .add_extension(
            x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(ip))]), False
        )
        .sign(key, hashes.SHA256())
    )
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    with tempfile.TemporaryDirectory() as folder:
        pem = Path(folder) / "session.pem"
        pem.write_bytes(
            cert.public_bytes(serialization.Encoding.PEM)
            + key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )
        ctx.load_cert_chain(pem)
    return ctx, cert.fingerprint(hashes.SHA256()).hex(":")


PRIVATE = [
    ipaddress.ip_network(n)
    for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8")
]


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def page(self, body, code=200):
        data = (
            '<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">'
            "<title>GGTorrent</title><style>body{font:17px system-ui;background:#101624;color:white;margin:1rem;overflow-wrap:anywhere}"
            "button,input{font:inherit;padding:.6em;margin:.2em;border-radius:.5em;border:0}button{background:#75e3bd}</style>"
            "<h2>GGTorrent</h2>" + body
        ).encode()
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'",
        )
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.page(
            '<form method=post action="/"><input type=password name=token autocomplete=off placeholder="Код с ПК"><button>Войти</button></form>'
        )

    def do_POST(self):
        s = self.server
        if (
            "Transfer-Encoding" in self.headers
            or len(self.headers.get_all("Content-Length", [])) != 1
        ):
            return self.page("Ошибка", 400)
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 < n <= 512:
                raise ValueError()
            raw = self.rfile.read(n)
            if len(raw) != n:
                raise ValueError()
            values = parse_qs(
                raw.decode("ascii"), max_num_fields=2, keep_blank_values=True, strict_parsing=True
            )
            if set(values) - {"token", "action"} or any(len(v) != 1 for v in values.values()):
                raise ValueError()
        except ValueError:
            return self.page("Ошибка", 400)
        if (
            self.path != "/"
            or self.headers.get_all("Host") != [s.addr]
            or self.headers.get_all("Origin") != ["https://" + s.addr]
        ):
            return self.page("Отказано", 403)
        if (
            not secrets.compare_digest(values.get("token", [""])[0].encode(), s.token.encode())
            or time.monotonic() >= s.expires
        ):
            return self.page("Проверьте код или срок сеанса", 403)
        rows = s.rows
        action = values.get("action", [""])[0]
        if action:
            op, _, k = action.partition("/")
            if op not in ("pause", "resume") or k not in rows:
                return self.page("Недоступно", 400)
            try:
                s.commands.put_nowait((k, op))
            except queue.Full:
                return self.page("Повторите позже", 429)
        body = f'<form method=post action="/"><input type=hidden name=token value="{s.token}"><button>Обновить</button>'
        if action:
            body += " Команда в очереди. Обновите список через секунду."
        for k, line in rows.items():
            body += "<p>" + html.escape(line) + "</p>"
            for op, text in [("pause", "Пауза"), ("resume", "Продолжить")]:
                body += (
                    f'<button name=action value="{op}/{html.escape(k, quote=True)}">{text}</button>'
                )
        self.page(body + "</form>")


class Remote(http.server.ThreadingHTTPServer):
    allow_reuse_address = False

    def __init__(self, ip):
        if not any(ipaddress.ip_address(ip) in net for net in PRIVATE):
            raise ValueError("Выберите частный адрес локальной сети")
        self.ctx, self.fingerprint = tls(ip)
        self.commands = queue.Queue(20)
        self.rows = {}
        self.slots = threading.BoundedSemaphore(6)
        self.token = secrets.token_urlsafe(16)
        self.expires = time.monotonic() + 8 * 3600
        super().__init__((ip, 0), Handler)
        self.addr = f"{ip}:{self.server_port}"
        threading.Thread(target=self.serve_forever, args=(0.1,), daemon=True).start()

    def verify_request(self, request, address):
        return any(
            ipaddress.ip_address(address[0]) in net for net in PRIVATE
        ) and self.slots.acquire(False)

    def process_request_thread(self, request, address):
        try:
            request.settimeout(4)
            with self.ctx.wrap_socket(request, server_side=True) as conn:
                self.finish_request(conn, address)
        except OSError:
            pass
        finally:
            request.close()
            self.slots.release()

    def stop(self):
        self.expires = 0
        self.rows = {}
        self.shutdown()
        self.server_close()


def panel(w, interfaces):
    from PySide6.QtWidgets import QDialog, QVBoxLayout, QLabel, QPushButton, QComboBox, QLineEdit

    d = QDialog(w)
    d.setWindowTitle("Управление с телефона")
    d.setMinimumWidth(530)
    layout = QVBoxLayout(d)
    desc = QLabel(
        "Только для доверенной локальной сети. Телефон увидит названия, прогресс и кнопки паузы и продолжения. Доступ на 8 часов или до выхода. Правила брандмауэра не меняются."
    )
    desc.setWordWrap(True)
    layout.addWidget(desc)
    ips = QComboBox()
    for ip, name in interfaces():
        if any(ipaddress.ip_address(ip) in net for net in PRIVATE[:3]):
            ips.addItem(name + " · " + ip, ip)
    layout.addWidget(ips)
    labels = []
    for title in ("Адрес HTTPS", "Отпечаток сертификата SHA-256", "Код доступа"):
        layout.addWidget(QLabel(title))
        field = QLineEdit()
        field.setReadOnly(True)
        labels.append(field)
        layout.addWidget(field)
    note = QLabel(
        "Сертификат временный. До ввода кода сверьте весь отпечаток в браузере телефона с ПК. Если проверить его нельзя, не подключайтесь."
    )
    note.setWordWrap(True)
    layout.addWidget(note)
    toggle = QPushButton()
    layout.addWidget(toggle)

    def refresh():
        r = w.remote
        ips.setEnabled(not r)
        toggle.setText("Отключить доступ" if r else "Включить на выбранном адресе")
        toggle.setEnabled(bool(r or ips.count()))
        for field, text in zip(
            labels, ["https://" + r.addr, r.fingerprint, r.token] if r else [""] * 3
        ):
            field.setText(text)
            field.setCursorPosition(0)

    def change():
        if w.remote:
            w.remote.stop()
            w.remote = None
        else:
            w.remote = Remote(ips.currentData())
        w.tick()
        refresh()

    toggle.clicked.connect(lambda: w.safe(change))
    refresh()
    d.exec()
    d.deleteLater()
