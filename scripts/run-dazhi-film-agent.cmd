@echo off
cd /d "%~dp0.."
set "DAZHI_APP_VERSION=0.1.0"
set "DAZHI_FFMPEG=%~dp0..\vendor\DazhiApp\app\resources\ffmpeg\bin\ffmpeg.exe"
"%~dp0..\vendor\DazhiApp\app\resources\runtime\node.exe" "%~dp0..\vendor\DazhiApp\app\resources\film-agent\service\server.mjs" --config "%~dp0..\config\dazhi\film-agent.config.json" >> "%~dp0..\logs\dazhi-film-agent.log" 2>> "%~dp0..\logs\dazhi-film-agent.err.log"
