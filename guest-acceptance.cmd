@echo off
setlocal
title GGTorrent - isolated Windows 11 acceptance test
cd /d "%~dp0" || exit /b 1
echo GGTorrent acceptance test
ver
set "LAB=%TEMP%\GGTorrentTest-%RANDOM%-%RANDOM%"
if exist "%LAB%" goto error
mkdir "%LAB%" || goto error
set "LOCALAPPDATA=%LAB%"
set "APP=%LAB%\Windows Test"
set "KEY=HKCU\Software\GGTorrentLocalInstallerTestQA"
reg query "%KEY%" >nul 2>nul && goto error
echo Installing in a temporary directory...
start "" /wait "%~dp0setup.exe" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /DIR="%APP%" /TASKS="torrent,magnet" /LOG="%LAB%\install.log"
if errorlevel 1 goto error
if not exist "%APP%\GGTorrent.exe" goto error
reg query "%KEY%\Classes\GGTorrent.Magnet\shell\open\command" >nul || goto error
reg query "%KEY%\Classes\GGTorrent.Torrent\shell\open\command" >nul || goto error
echo PASS Install and both test associations
start "" /wait "%APP%\GGTorrent.exe" --self-test
if errorlevel 1 goto error
echo PASS Local magnet, file transfer, resume, Qt, RSS and update dialog
start "" /wait "%~dp0setup.exe" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /DIR="%APP%" /TASKS="torrent,magnet" /GGWAIT=0 /LOG="%LAB%\repair.log"
if errorlevel 1 goto error
start "" /wait "%APP%\GGTorrent.exe" --self-test
if errorlevel 1 goto error
echo PASS Reinstall and smoke test
start "" /wait "%APP%\unins000.exe" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART
if errorlevel 1 goto error
if exist "%APP%\GGTorrent.exe" goto error
reg query "%KEY%" >nul 2>nul && goto error
echo PASS Uninstall and test registry cleanup
echo ALL TESTS PASSED
pause
exit /b 0
:error
echo FAILED. Logs in "%LAB%"
pause
exit /b 1

