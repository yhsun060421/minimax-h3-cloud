@echo off
cd /d "%~dp0.."
"%~dp0..\vendor\DazhiApp\app\resources\runtime\node.exe" "%~dp0..\scripts\h3_minimax_bridge.mjs" >> "%~dp0..\logs\h3-minimax-bridge.log" 2>> "%~dp0..\logs\h3-minimax-bridge.err.log"
