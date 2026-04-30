請@echo off
REM 台水群管機器人 v2.0 - Windows 啟動器
title OSC Telegram Bot v2.0
color 0A

echo.
echo ========================================
echo   🤖 台水群管機器人 v2.0 重構版
echo ========================================
echo.

REM 切換到專案目錄
cd /d "%~dp0"

REM 檢查 Python
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Python 未安裝或不在 PATH
    pause
    exit /b 1
)

REM 安裝/更新依賴 (最小化)
echo 📦 安裝依賴...
pip install --upgrade pip
pip install python-telegram-bot==20.7 pydantic-settings==2.3 aiosqlite APScheduler python-dotenv rich aiofiles typing-extensions

REM 啟動機器人
echo.
echo 🚀 啟動機器人...
echo 按 Ctrl+C 停止
echo.
python run.py

REM 錯誤處理
if errorlevel 1 (
    echo.
    echo ❌ 啟動失敗，請檢查日誌 (logs/bot.log)
)

echo.
pause

