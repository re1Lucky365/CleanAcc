@echo off
setlocal enabledelayedexpansion

echo 🚀 Starting CleanAcc Bot...

REM Check if .env exists
if not exist .env (
    echo ❌ .env file not found!
    echo 📝 Please copy .env.example to .env and configure it
    pause
    exit /b 1
)

REM Create necessary directories
if not exist logs mkdir logs
if not exist sessions mkdir sessions
if not exist data mkdir data

REM Check Python installation
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Python is not installed or not in PATH!
    echo 💡 Please install Python 3.8+ from https://python.org
    pause
    exit /b 1
)

REM Install/update dependencies
if not exist .last_install (
    echo 📦 Installing dependencies...
    pip install -r requirements.txt
    echo. > .last_install
) else (
    for %%i in (requirements.txt) do set req_time=%%~ti
    for %%i in (.last_install) do set install_time=%%~ti
    
    REM Simple time comparison - install if requirements.txt is newer
    if "!req_time!" GTR "!install_time!" (
        echo 📦 Updating dependencies...
        pip install -r requirements.txt
        echo. > .last_install
    )
)

REM Check Redis connection (optional - will be handled by the app)
echo 🔍 Checking system requirements...

REM Set environment for Python
set PYTHONUNBUFFERED=1

REM Start the bot
echo 🤖 Starting bot...
python main.py

if errorlevel 1 (
    echo ❌ Bot exited with error
    pause
)

echo 👋 Bot stopped
pause