@echo off
chcp 936 >nul
setlocal EnableExtensions
cd /d "%~dp0"

if exist "%~dp0五子棋对战.exe" (
    echo 正在启动五子棋服务器（首次运行会申请一次防火墙授权）...
    start "" "%~dp0五子棋对战.exe" --server-only %*
    exit /b 0
)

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

echo 五子棋服务器启动中（监听 0.0.0.0:9527，按 Ctrl+C 停止）...
echo 局域网内的其他电脑请在登录页填写本机 IP。
echo.
%PY% run_server.py --host 0.0.0.0 %*

echo.
echo 服务器已停止，按任意键关闭窗口。
pause >nul
exit /b 0