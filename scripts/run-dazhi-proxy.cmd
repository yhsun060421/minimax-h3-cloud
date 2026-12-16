@echo off
cd /d "%~dp0.."
"%~dp0..\vendor\DazhiApp\app\resources\runtime\node.exe" "%~dp0..\scripts\dazhi_proxy.mjs" >> "%~dp0..\logs\dazhi-proxy.log" 2>> "%~dp0..\logs\dazhi-proxy.err.log"
