@echo off
cd /d D:\projects\firstpr
if not exist logs mkdir logs
set tries=0
:waitdocker
docker info >nul 2>&1
if not errorlevel 1 goto dockerup
set /a tries+=1
if %tries% GEQ 30 (
  echo [docker engine not ready after 5 min, daily job skipped] >> logs\daily.log
  exit /b 1
)
ping -n 11 127.0.0.1 >nul
goto waitdocker
:dockerup
docker compose up -d --wait >> logs\daily.log 2>&1
if errorlevel 1 (
  echo [docker compose failed, daily job skipped] >> logs\daily.log
  exit /b 1
)
.venv\Scripts\python.exe -u scripts\run_daily.py >> logs\daily.log 2>&1