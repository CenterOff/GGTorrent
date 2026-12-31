import sys

if __name__ == "__main__" and sys.argv[1:] == ["--icon-worker"]:
    from task_icons import worker

    worker()
    sys.exit(0)

import skin, shellopen
from PySide6.QtCore import QTimer
from client import QApplication, Client, Engine, QMessageBox, Path

if __name__ == "__main__":
    app = QApplication(sys.argv[:1])
    app.setApplicationName("GGTorrent")
    from build_info import VERSION

    app.setApplicationVersion(VERSION)
    skin.install(app)
    if sys.argv[1:] == ["--self-test"]:
        try:
            import smoke, tempfile, remote

            server = remote.Remote("127.0.0.1")
            server.stop()
            with tempfile.TemporaryDirectory() as tmp:
                smoke.test(Path(tmp), app)
                smoke.gui(Path(tmp), app)
        except Exception:
            if not getattr(sys, "frozen", False):
                raise
            import traceback, tempfile

            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf8", prefix="GGTorrent-selftest-", suffix=".log", delete=False
            ) as report:
                traceback.print_exc(file=report)
            sys.exit(1)
    else:
        try:
            urls = sys.argv[1:]
            if shellopen.forward(urls):
                sys.exit(0)

            def restore_profile():
                return (
                    QMessageBox.question(
                        None,
                        "Восстановить настройки?",
                        "Основные настройки недоступны. Использовать резервную копию? Проверьте сетевую привязку. "
                        "Задачи будут остановлены, RSS и обновления переключены в ручной режим. "
                        "Повреждённый файл сохранится отдельно.",
                        QMessageBox.Yes | QMessageBox.No,
                        QMessageBox.No,
                    )
                    == QMessageBox.Yes
                )

            window = Client(Engine(confirm_restore=restore_profile))

            def opened(items):
                window.restore()
                if items:
                    window.safe(lambda: window.sources(items))

            window.ipc = shellopen.listen(window, opened)
            if urls:
                QTimer.singleShot(0, lambda: opened(urls))
            target = next(
                (
                    screen
                    for screen in app.screens()
                    if screen.geometry().width() == 1920 and screen.geometry().x() > 0
                ),
                None,
            )
            if target:
                window.setScreen(target)
                window.move(target.availableGeometry().center() - window.rect().center())
        except Exception as ex:
            QMessageBox.critical(None, "GGTorrent", str(ex))
            sys.exit(1)

        app.setQuitOnLastWindowClosed(False)
        window.exited.connect(app.quit)
        window.show()
        sys.exit(app.exec())
