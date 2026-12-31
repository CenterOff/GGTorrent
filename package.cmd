@echo off
cd /d "%~dp0"
.release\Scripts\python.exe -c "import sys,ssl;assert sys.version_info[:3]==(3,12,16) and ssl.OPENSSL_VERSION.split()[1]=='3.5.10'" || exit /b 1
.release\Scripts\python.exe build_info.py || exit /b 1
call build.cmd || exit /b 1
.release\Scripts\python.exe -m PyInstaller --noconfirm --onedir --windowed --distpath dist-next --exclude-module tkinter --icon assets/drive.ico --add-data "assets;assets" --name GGTorrent --add-binary "lab.dll;." --version-file build\version.txt --add-data "VERSION;." --add-data "REPOSITORY;." --add-data "notices;licenses" start.py || exit /b 1
.release\Scripts\python.exe runtime_files.py || exit /b 1


