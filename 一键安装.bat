@echo off
call "%~dp0env.bat"
call install.bat
if errorlevel 1 (echo 安装失败，请检查网络或阅读 README.md) else (echo 安装完成，请双击启动工作台)
pause
