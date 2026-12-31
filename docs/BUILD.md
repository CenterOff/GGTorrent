# Сборка для Windows x64

Запустите PowerShell в корне репозитория. Используйте uv и Inno Setup 6 с русским языковым файлом.

~~~powershell
uv python install 3.12.16 --no-bin --no-registry
uv venv --python 3.12.16 .release
uv pip install --python .release/Scripts/python.exe -r packaging/requirements-release.txt
.release/Scripts/python.exe packaging/check_build_env.py
.\packaging\package.cmd
ISCC.exe packaging\GGTorrent.iss
~~~

Клиент появится в src/dist-next/GGTorrent, установщик в src/release.

Для запуска из исходников после сборки выполните следующую команду.

~~~powershell
.release/Scripts/python.exe src/start.py
~~~

При распространении приложите соответствующие исходники GGTorrent, лицензии и исходники Qt. См. [инструкции для Qt](../src/notices/SOURCE.txt). Скрипты подготовки исходников Qt из packaging запускаются из каталога src.
