@echo off
cd /d D:\projects\firstpr
if not exist logs mkdir logs
docker compose up -d >> logs\daily.log 2>&1
.venv\Scripts\python.exe scripts\run_daily.py >> logs\daily.log 2>&1