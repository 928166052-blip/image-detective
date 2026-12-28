@echo off
call "%~dp0env.bat"
.venv\Scripts\python.exe key_store.py
pause
