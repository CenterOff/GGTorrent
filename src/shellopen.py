from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtCore import QTimer
from pathlib import Path
import json, os, hashlib

NAME = (
    "GGTorrent-" + hashlib.sha256(os.environ["LOCALAPPDATA"].casefold().encode()).hexdigest()[:24]
)
LIMIT = 256 * 1024


def validate_urls(urls):
    if not isinstance(urls, list) or len(urls) > 100:
        raise ValueError("До 100 задач за один раз")
    for s in urls:
        if not isinstance(s, str) or len(s) > 65536 or any(ord(ch) < 32 for ch in s):
            raise ValueError("Недопустимый аргумент")
        if not s.lower().startswith("magnet:?") and not (
            Path(s).is_absolute()
            and not s.startswith(("\\\\", "//"))
            and s.lower().endswith(".torrent")
        ):
            raise ValueError("Нужны локальные .torrent или magnet-ссылки")
    return urls


def forward(urls, name=NAME):
    msg = json.dumps(validate_urls(urls), ensure_ascii=False).encode() + b"\n"
    if len(msg) > LIMIT:
        raise ValueError("Слишком много данных")
    sock = QLocalSocket()
    sock.connectToServer(name)
    if not sock.waitForConnected(500):
        return False
    if sock.write(msg) != len(msg) or (sock.bytesToWrite() and not sock.waitForBytesWritten(2000)):
        raise RuntimeError("Не удалось передать запрос")
    sock.disconnectFromServer()
    return True


def listen(owner, callback, name=NAME):
    srv = QLocalServer(owner)
    srv.setSocketOptions(QLocalServer.UserAccessOption)
    if not srv.listen(name):
        raise RuntimeError(srv.errorString())

    def receive(sock):
        if sock.bytesAvailable() > LIMIT:
            sock.abort()
        elif sock.canReadLine():
            data = bytes(sock.readLine())
            sock.disconnectFromServer()
            try:
                urls = validate_urls(json.loads(data.decode()))
            except (ValueError, RecursionError):
                return
            QTimer.singleShot(0, lambda: callback(urls))

    def accept():
        while srv.hasPendingConnections():
            sock = srv.nextPendingConnection()
            sock.setReadBufferSize(LIMIT + 1)
            sock.readyRead.connect(lambda s=sock: receive(s))
            sock.disconnected.connect(sock.deleteLater)
            timer = QTimer(sock)
            timer.setSingleShot(True)
            timer.timeout.connect(sock.abort)
            timer.start(4000)
            receive(sock)

    srv.newConnection.connect(accept)
    return srv
