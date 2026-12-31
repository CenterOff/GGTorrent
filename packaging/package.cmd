@echo off
cd /d "%~dp0..\src" || exit /b 1
if not defined GG_PY set "GG_PY=%~dp0..\.release\Scripts\python.exe"
"%GG_PY%" -c "import sys,ssl;assert sys.version_info[:3]==(3,12,16) and ssl.OPENSSL_VERSION.split()[1]=='3.5.10'" || exit /b 1
"%GG_PY%" build_info.py || exit /b 1
call "%~dp0build.cmd" || exit /b 1
"%GG_PY%" -m PyInstaller --noconfirm --onedir --windowed --distpath dist-next --exclude-module tkinter --icon assets/drive.ico --add-data "assets;assets" --name GGTorrent --add-binary "lab.dll;." --version-file build\version.txt --add-data "VERSION;." --add-data "REPOSITORY;." --add-data "notices;licenses" start.py || exit /b 1
"%GG_PY%" "%~dp0runtime_files.py" || exit /b 1
