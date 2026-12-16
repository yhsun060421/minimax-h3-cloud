@echo off
cd /d "%~dp0..\vendor\Toonflow-app"
set "TOONFLOW_DATA_DIR=%~dp0..\data\toonflow"
set "TOONFLOW_SERVER_PORT=3000"
C:\Users\Cabbage\.cherrystudio\bin\bun.exe build\server\index.js >> "%~dp0..\logs\toonflow-server.log" 2>> "%~dp0..\logs\toonflow-server.err.log"
