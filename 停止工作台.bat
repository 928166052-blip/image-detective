@echo off
call "%~dp0env.bat"
if not exist .venv\Scripts\python.exe exit /b 0
.venv\Scripts\python.exe launch.py --stop
if errorlevel 1 pause
