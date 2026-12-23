@echo off
cd /d D:\projects\firstpr
if not exist logs mkdir logs
docker compose up -d --wait >> logs\daily.log 2>&1
if errorlevel 1 (
  echo [docker failed, daily job skipped] >> logs\daily.log
  exit /b 1
)
.venv\Scripts\python.exe scripts\run_daily.py >> logs\daily.log 2>&1