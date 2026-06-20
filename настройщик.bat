@echo off
chcp 65001 >nul
title KWORK bot - nastroyka
set PYTHONUTF8=1
cd /d "%~dp0"

where python >nul 2>nul
if %errorlevel%==0 (
    python setup_env.py
    goto :eof
)

where py >nul 2>nul
if %errorlevel%==0 (
    py setup_env.py
    goto :eof
)

echo.
echo [ERROR] Python ne nayden.
echo Ustanovite Python 3.10+ s sayta https://python.org/downloads
echo Pri ustanovke otmette galochku "Add Python to PATH".
echo.
pause
