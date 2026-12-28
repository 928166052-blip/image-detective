@echo off
call "%~dp0env.bat"
echo 请先停止工作台。按任意键更新项目依赖，关闭窗口可取消。
pause
copy /Y requirements.txt .cache\requirements.bak >nul
copy /Y package-lock.json .cache\package-lock.bak >nul
.tools\uv.exe pip compile --upgrade requirements.in -o requirements.txt || goto fail
.tools\uv.exe pip sync --python .venv\Scripts\python.exe requirements.txt || goto fail
.tools\uv.exe pip check || goto fail
.venv\Scripts\python.exe -c "import engines,fastapi,uvicorn" || goto fail
call npm.cmd update --no-fund || goto fail
call npm.cmd run build || goto fail
call npm.cmd audit
.tools\uv.exe tool run --python 3.12 pip-audit -r requirements.txt --no-deps --disable-pip --cache-dir .cache/audit
echo 更新完成，请检查上方审计信息。内置 PicImageSearch 版本保持不变。
pause
exit /b 0
:fail
echo 更新失败，正在还原依赖。
copy /Y .cache\requirements.bak requirements.txt >nul
copy /Y .cache\package-lock.bak package-lock.json >nul
.tools\uv.exe pip sync --python .venv\Scripts\python.exe requirements.txt
call npm.cmd ci --no-fund
call npm.cmd run build
pause
