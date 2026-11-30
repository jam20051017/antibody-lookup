@echo off
chcp 936 >nul
title 抗体信息快速检索工具
cd /d "%~dp0"

echo ============================================================
echo   抗体信息快速检索工具
echo ============================================================
echo.

rem ---------- 1. 找一个真正可用的 Python ----------
set "PYEXE="
py -3 --version >nul 2>nul
if not errorlevel 1 set "PYEXE=py -3"
if not defined PYEXE (
    python --version >nul 2>nul
    if not errorlevel 1 set "PYEXE=python"
)
if not defined PYEXE (
    echo [错误] 没有找到可用的 Python。
    echo.
    echo    请先安装 Python 3.9 或更高版本：
    echo      https://www.python.org/downloads/
    echo    安装时务必勾选 "Add python.exe to PATH"，装完重开本窗口再试。
    echo.
    pause
    exit /b 1
)

echo [1/3] Python：
%PYEXE% --version
echo.

rem ---------- 2. 依赖 ----------
echo [2/3] 检查依赖 ...
%PYEXE% -c "import openpyxl, requests, playwright" >nul 2>nul
if errorlevel 1 (
    echo        首次运行，正在安装依赖（约 1-3 分钟，请勿关闭窗口）...
    %PYEXE% -m pip install -r requirements.txt
    if errorlevel 1 (
        echo.
        echo [错误] 依赖安装失败。可尝试在国内镜像下重试：
        echo        %PYEXE% -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
        echo        然后重新双击本文件。
        pause
        exit /b 1
    )
)

%PYEXE% -c "from playwright.sync_api import sync_playwright; p=sync_playwright().start(); p.chromium.launch(headless=True).close(); p.stop()" >nul 2>nul
if errorlevel 1 (
    echo        正在下载浏览器组件（仅首次，约 150MB）...
    %PYEXE% -m playwright install chromium
)

echo.
echo [3/3] 启动检索界面 ...
echo       浏览器会自动打开；如未打开，请手动访问下方地址。
echo       本窗口必须保持开启，关闭窗口即停止服务。
echo.

%PYEXE% run.py
set "RC=%errorlevel%"

echo.
if not "%RC%"=="0" (
    echo [提示] 程序异常退出（代码 %RC%）。请把上面的报错信息截图反馈。
) else (
    echo 服务已停止。
)
echo.
pause
