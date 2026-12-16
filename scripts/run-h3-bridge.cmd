@echo off
cd /d "%~dp0.."
D:\Node.js\node.exe scripts\h3_bridge.mjs >> logs\h3-bridge.log 2>> logs\h3-bridge.err.log
