@echo off
cd /d "%~dp0"
.release\Scripts\python.exe -m ziglang c++ -shared -O2 -fno-exceptions -fno-rtti -nostdlib++ native\lab.cpp -o lab.dll
