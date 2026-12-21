@echo off
cd /d "%~dp0.."
".venv\Scripts\python.exe" "scripts\run_v4_cloud_batch.py" >> "logs\film-v4-batch-scheduler.log" 2>&1
