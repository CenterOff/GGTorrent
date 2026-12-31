import sys, winreg
from pathlib import Path
from PySide6.QtWidgets import QMessageBox
from PySide6.QtGui import QDesktopServices
from PySide6.QtCore import QUrl


def entries(exe):
    base = r"Software\GGTorrent\Capabilities"
    yield base, "ApplicationName", "GGTorrent"
    yield base, "ApplicationDescription", "Клиент BitTorrent для Windows"
    yield base, "ApplicationIcon", f'"{exe}",0'
    for key, ext, kind in [
        ("FileAssociations", ".torrent", "Torrent"),
        ("URLAssociations", "magnet", "Magnet"),
    ]:
        prog = "GGTorrent." + kind
        path = "Software\\Classes\\" + prog
        yield path, "", "GGTorrent " + kind
        if kind == "Magnet":
            yield path, "URL Protocol", ""
        yield path + r"\DefaultIcon", "", f'"{exe}",0'
        yield path + r"\shell\open\command", "", f'"{exe}" "%1"'
        yield base + "\\" + key, ext, prog
    yield r"Software\RegisteredApplications", "GGTorrent", base


def register(w):
    if not getattr(sys, "frozen", False):
        raise ValueError("Откройте установленную сборку GGTorrent.exe")
    if (
        QMessageBox.question(
            w,
            "Интеграция с Windows",
            "Добавить эту копию GGTorrent в список приложений Windows для .torrent и magnet? Выбор приложения по умолчанию останется за вами.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        != QMessageBox.Yes
    ):
        return
    for path, name, value in entries(Path(sys.executable)):
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_WRITE) as key:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
    QDesktopServices.openUrl(QUrl("ms-settings:defaultapps"))
