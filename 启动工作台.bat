@echo off
call "%~dp0env.bat"
title Image Detective
if not exist .venv\Scripts\python.exe goto install
if exist dist\index.html goto run
:install
call install.bat
if errorlevel 1 goto fail
:run
.venv\Scripts\python.exe launch.py
if not errorlevel 1 exit /b 0
:fail
echo 启动失败，请检查端口 17653 或重新安装。
pause
