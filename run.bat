@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Запуск KWORK Telegram бота...
python bot.py
pause
