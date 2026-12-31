# Windows x64

Для сборки нужны PowerShell, uv, [Visual C++ Runtime x64](https://aka.ms/vc14/vc_redist.x64.exe) и Inno Setup 6 с русским языковым файлом для упаковки мастера. Для сборки приложения сертификат не требуется.

~~~powershell
uv python install 3.12.16 --no-bin --no-registry
uv venv --python 3.12.16 .release
uv pip install --python .release/Scripts/python.exe -r requirements-release.txt
.release/Scripts/python.exe check_build_env.py
.\package.cmd
$env:QT_QPA_PLATFORM = 'offscreen'
.release/Scripts/python.exe -X utf8 -m unittest discover
.release/Scripts/python.exe verify_recovery.py
.release/Scripts/python.exe verify_route_switch.py
.release/Scripts/python.exe verify_icon_first.py
ISCC.exe GGTorrent.iss
~~~

package.cmd запускает build.cmd для native/lab.cpp, создаёт lab.dll и собирает dist-next/GGTorrent. При работе без упаковки перед первым тестом выполните build.cmd. Версию задаёт VERSION. Обновляйте её перед новой сборкой. Два теста подписи требуют release/update.json и соответствующего установщика. На чистом клоне они пропускаются.

Вариант для проверки мастера собирается через ISCC.exe /DVerify GGTorrent.iss. Выполните verify-installer.ps1, затем verify-upgrade.ps1 при наличии предыдущего тестового установщика. Для гостевой проверки скопируйте только вариант /DVerify под именем setup.exe рядом с guest-acceptance.cmd на тестовую машину.

networking отвечает за маршрут, скорость и задержку. persistence хранит историю и состояние задач. presentation содержит интерфейс замера и VPN. services работает с каталогом и RSS. Ядро клиента находится в core.py, окно запускается из start.py.

## Комплект исходников и лицензий

Для комплекта издателя в корне создайте каталоги build и release. Выполните через Python из .release скрипты qt_sources.py, qt_notices.py и companion.py. Сценарий sign-release.ps1 для локального тестирования использует личный ключ издателя в его хранилище Windows. Ключ в исходники не входит. Для самостоятельной сборки пропустите подписание. Для форка со своим обновлением используйте свой сертификат, ключ и репозиторий.

Локальные стадии подписания выполняются в порядке payload после package.cmd, verify после компиляции /DVerify и setup после обычной компиляции. Затем выполните prepare_assets.py и verify_release.py. Подготовленный каталог github-v… в release содержит установщик, код, уведомления, исходники Qt, список файлов, манифест и контрольные суммы. Публикация выполняется отдельно.

## Обновления

Пустой REPOSITORY означает тестовую сборку. Для выпуска заполните REPOSITORY одной строкой owner/repo и добавьте публичный сертификат RSA в notices/GGTorrent-update.cer и список source-files.txt. Для публикации используйте отдельный ключ обновлений. Его закрытая часть остаётся у издателя в личном хранилище Windows. Автоматические запросы по умолчанию выключены. Канал нового профиля определяется версией приложения.

В публичном режиме пропускайте локальные стадии payload и verify. При наличии доверенной подписи подпишите EXE и lab.dll до компиляции установщика, а установщик до подписания манифеста. Вызов sign-release.ps1 -Stage setup в публичном режиме создаёт только манифест. Применяйте prepare_assets.py после окончательной сборки. Сравните source-files.txt с перечнем файлов в Git и проверьте архив verify_release.py. Не изменяйте уже опубликованные файлы версии.
