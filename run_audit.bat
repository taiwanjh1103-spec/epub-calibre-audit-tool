@echo off
chcp 65001 >nul
set "BOOK_DIR=%~dp0"
if "%BOOK_DIR:~-1%"=="\" set "BOOK_DIR=%BOOK_DIR:~0,-1%"

set "IN_DIR=%~1"
set "OUT_DIR=%~2"
if "%IN_DIR%"=="" set "IN_DIR=%BOOK_DIR%"
if "%OUT_DIR%"=="" set "OUT_DIR=%BOOK_DIR%"

set "PY_CMD="
where python >nul 2>nul && set "PY_CMD=python"
if "%PY_CMD%"=="" where py >nul 2>nul && set "PY_CMD=py"

if "%PY_CMD%"=="" (
    echo [錯誤] 找不到 Python，請先安裝 Python 並勾選 Add Python to PATH。
    pause
    exit /b 1
)

%PY_CMD% "%BOOK_DIR%\audit_epub.py" "%IN_DIR%" "%OUT_DIR%"
echo.
pause
