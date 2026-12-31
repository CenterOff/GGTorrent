from PySide6.QtCore import QUrl, Qt
import skin
from lang import tr
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QLabel,
    QPushButton,
    QDialogButtonBox,
    QMessageBox,
)

SITES = (
    ("Игры", "0 A.D.", "https://play0ad.com/download/"),
    ("Приложения", "LibreOffice", "https://www.libreoffice.org/download/"),
    ("Операционные системы", "Ubuntu", "https://ubuntu.com/download/alternative-downloads"),
    ("Операционные системы", "Debian", "https://www.debian.org/CD/torrent-cd/"),
    ("Операционные системы", "Fedora", "https://fedoraproject.org/torrents/"),
    ("Операционные системы", "Arch Linux", "https://archlinux.org/download/"),
)


class Catalog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(tr("Официальные источники торрентов"))
        self.setMinimumWidth(530)
        layout = QVBoxLayout(self)
        layout.setSpacing(8)
        layout.setContentsMargins(22, 18, 22, 18)
        title = skin.label(self.windowTitle(), "sectionTitle")
        title.setWordWrap(True)
        layout.addWidget(title)
        note = QLabel(
            tr(
                "Ссылка откроется в браузере. На странице проекта выберите Torrent или BitTorrent. "
                "Перед запуском проверьте подпись или контрольную сумму файла, если издатель их предоставляет."
            )
        )
        note.setObjectName("sub")
        note.setWordWrap(True)
        layout.addWidget(note)
        last = None
        for group, title, url in SITES:
            if group != last:
                layout.addSpacing(4)
                layout.addWidget(skin.label(tr(group), "metric"))
                last = group
            button = QPushButton(title + "     ·     " + QUrl(url).host())
            button.setObjectName("source")
            if self.isRightToLeft():
                button.setStyleSheet("text-align:right")
            button.setIcon(skin.icon("publisher", skin.INK["primary"]))
            button.setAccessibleDescription(url)
            button.setToolTip(url)
            button.setAutoDefault(False)
            button.clicked.connect(lambda _, link=url: self.open_site(link))
            layout.addWidget(button)
        box = QDialogButtonBox(QDialogButtonBox.Close)
        box.button(QDialogButtonBox.Close).setText(tr("Закрыть"))
        box.rejected.connect(self.reject)
        layout.addWidget(box)

    def open_site(self, url):
        if not QDesktopServices.openUrl(QUrl(url)):
            QMessageBox.warning(self, tr("Браузер"), tr("Не удалось открыть страницу."))
