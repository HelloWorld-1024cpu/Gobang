@echo off
chcp 936 >nul
setlocal EnableExtensions
cd /d "%~dp0"

rem 可选的客户端数量，默认 1（主机窗口内已经包含一个客户端）
set "CLIENTS=%~1"
if "%CLIENTS%"=="" set "CLIENTS=1"
echo %CLIENTS%| findstr /R "^[0-9][0-9]*$" >nul 2>nul
if errorlevel 1 set "CLIENTS=1"

set "PORT=9527"
set "EXE=%~dp0五子棋对战.exe"

if not exist "%EXE%" goto use_python

rem ==================== 有 exe：优先使用打包程序 ====================
netstat -ano | findstr ":%PORT% " | findstr /I "LISTENING" >nul 2>nul
if not errorlevel 1 goto join_existing

echo 正在启动五子棋主机（自动以本机 IP 开服）...
echo 首次运行会弹出防火墙授权，请按提示允许；正在等待服务器就绪 ...
start "" "%EXE%" --host --port %PORT%
call :wait_port %PORT% 120
if errorlevel 1 (
    echo [错误] 服务器未能在 120 秒内启动，请查看 logs\gomoku.log。
    exit /b 1
)
for /l %%i in (2,1,%CLIENTS%) do (
    echo 正在启动客户端 %%i ...
    start "" "%EXE%" --client 127.0.0.1 --port %PORT%
)
echo.
echo 主机已启动。局域网内其他电脑运行本程序，在登录页填写本机 IP 即可加入。
echo 本机可继续双击本文件或「启动客户端.bat」打开更多客户端。
ping -n 3 127.0.0.1 >nul
exit /b 0

:join_existing
echo 检测到端口 %PORT% 已有服务器，直接作为客户端加入 ...
for /l %%i in (1,1,%CLIENTS%) do (
    start "" "%EXE%" --client 127.0.0.1 --port %PORT%
)
ping -n 2 127.0.0.1 >nul
exit /b 0

rem ==================== 没有 exe：回退到 Python 源码 ====================
:use_python
set "PY="
py -3 --version >nul 2>nul && set "PY=py -3"
if not defined PY (
    python --version >nul 2>nul && set "PY=python"
)
if not defined PY (
    echo [错误] 未找到「五子棋对战.exe」，也未找到可用的 Python 3。
    echo        请将 exe 放在本文件同一目录，或安装 Python 3.10 及以上版本。
    pause
    exit /b 1
)

echo 未找到 exe，改用 Python 源码启动 ...
netstat -ano | findstr ":%PORT% " | findstr /I "LISTENING" >nul 2>nul
if errorlevel 1 (
    echo 正在启动服务器 ...
    start "五子棋服务器" %PY% run_server.py --host 0.0.0.0 --port %PORT%
    call :wait_port %PORT% 25
    if errorlevel 1 (
        echo [错误] 服务器未能在 25 秒内启动。
        pause
        exit /b 1
    )
) else (
    echo 检测到端口 %PORT% 已有服务器，直接复用。
)
for /l %%i in (1,1,%CLIENTS%) do (
    echo 正在启动客户端 %%i ...
    start "五子棋客户端" %PY% run_client.py --host 127.0.0.1 --port %PORT%
)
echo.
echo 已启动服务器与 %CLIENTS% 个客户端。
ping -n 2 127.0.0.1 >nul
exit /b 0

rem ==================== 等待端口开始监听 ====================
:wait_port
set "WAIT_PORT=%~1"
set /a WAIT_TRIES=%~2
:wait_loop
netstat -ano | findstr ":%WAIT_PORT% " | findstr /I "LISTENING" >nul 2>nul
if not errorlevel 1 exit /b 0
if %WAIT_TRIES% LEQ 0 exit /b 1
set /a WAIT_TRIES-=1
ping -n 2 127.0.0.1 >nul
goto wait_loop