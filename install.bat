@echo off
if not exist ".tools\uv.exe" (
 python -I bootstrap.py
 if errorlevel 1 exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
 .tools\uv.exe venv --python 3.12
 if errorlevel 1 exit /b 1
)
.tools\uv.exe pip sync --python .venv\Scripts\python.exe requirements.txt || exit /b 1
.tools\uv.exe pip check || exit /b 1
if not exist dist\index.html (
 call npm.cmd ci --no-fund
 if errorlevel 1 exit /b 1
 call npm.cmd run build
 if errorlevel 1 exit /b 1
)
exit /b 0
