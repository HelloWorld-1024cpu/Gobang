@echo off
chcp 936 >nul
setlocal EnableExtensions
cd /d "%~dp0"

set "SERVER=%~1"
set "EXE=%~dp0五子棋对战.exe"
if exist "%EXE%" goto use_exe

set "PY="
py -3 --version >nul 2>nul && set "PY=py -3"
if not defined PY (
    python --version >nul 2>nul && set "PY=python"
)
if not defined PY (
    echo [错误] 未找到「五子棋对战.exe」，也未找到可用的 Python 3。
    pause
    exit /b 1
)
if "%SERVER%"=="" (
    %PY% run_client.py %*
) else (
    %PY% run_client.py --host %SERVER% --port 9527
)
exit /b 0

:use_exe
if "%SERVER%"=="" (
    start "" "%EXE%" --client
) else (
    start "" "%EXE%" --client %SERVER% --port 9527
)
exit /b 0