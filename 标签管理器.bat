@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

rem ---- 1. 查找 Python 3.12+（优先 py 启动器，其次 PATH 中的 python）----
set "PY="
py -3 -c "import sys,tkinter;assert sys.version_info>=(3,12)" >nul 2>nul && set "PY=py -3"
if not defined PY python -c "import sys,tkinter;assert sys.version_info>=(3,12)" >nul 2>nul && set "PY=python"
if not defined PY (
    echo.
    echo [标签] 没有找到 Python 3.12 或更高版本。
    echo        请先安装 Python：https://www.python.org/downloads/
    echo        安装时务必勾选 "Add python.exe to PATH"，装完后重新双击本文件。
    echo.
    start "" https://www.python.org/downloads/
    pause
    exit /b 1
)

rem ---- 2. 首次运行自动安装依赖 Pillow ----
%PY% -c "import PIL" >nul 2>nul
if errorlevel 1 (
    echo [标签] 首次运行，正在安装依赖 Pillow，请稍候...
    %PY% -m pip install --user --disable-pip-version-check pillow
    if errorlevel 1 (
        echo.
        echo [标签] Pillow 安装失败，请检查网络后重试，或手动执行：
        echo        %PY% -m pip install pillow
        pause
        exit /b 1
    )
)

rem ---- 3. 用无黑窗的 pythonw 启动管理器 ----
for /f "delims=" %%i in ('%PY% -c "import sys;print(sys.executable)"') do set "PYEXE=%%i"
for %%d in ("%PYEXE%") do set "PYW=%%~dpdpythonw.exe"
if not exist "%PYW%" set "PYW=%PYEXE%"
start "" "%PYW%" "%~dp0foldertags.py" %*
