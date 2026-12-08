@echo off
chcp 936 >nul
cd /d "%~dp0"
echo 正在安装/检查 PyInstaller ...
py -3 -m pip install --disable-pip-version-check pyinstaller pygame-ce
if errorlevel 1 (
    echo [错误] PyInstaller 安装失败，请检查网络或手动安装。
    pause
    exit /b 1
)
echo.
echo 正在打包五子棋对战.exe ...
py -3 build_exe.py
if errorlevel 1 (
    echo.
    echo [错误] 打包失败，请查看上面的输出。
    pause
    exit /b 1
)
echo.
echo 打包完成：%~dp0五子棋对战.exe
pause
exit /b 0