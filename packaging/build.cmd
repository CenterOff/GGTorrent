@echo off
cd /d "%~dp0..\src" || exit /b 1
if not defined GG_PY set "GG_PY=%~dp0..\.release\Scripts\python.exe"
"%GG_PY%" -m ziglang c++ -shared -O2 -fno-exceptions -fno-rtti -nostdlib++ native\lab.cpp -o lab.dll
