@echo off
setlocal

cd /d "%~dp0"

python "%~dp0uid_gui.py"
if errorlevel 1 (
    echo.
    echo App bi loi khi mo. Vui long xem thong bao ben tren.
    echo Neu loi la khong tim thay Python, hay cai Python va tick Add Python to PATH.
    pause
)
