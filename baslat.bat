@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" goto :check_deps

set "PY_EXE="
call "%~dp0scripts\ensure_python.bat"
if errorlevel 1 goto :fail_pause
if not defined PY_EXE goto :fail_pause

echo LinguaPop ilk kez hazirlaniyor ^(sanal ortam olusturuluyor^)...
"%PY_EXE%" -m venv .venv
if errorlevel 1 (
    echo [HATA] Sanal ortam olusturulamadi.
    goto :fail_pause
)

:check_deps
".venv\Scripts\python.exe" -c "import PySide6" >nul 2>nul
if not errorlevel 1 goto :launch

echo Gerekli kutuphane ^(PySide6^) indiriliyor ve kuruluyor, lutfen bekleyin...
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul 2>nul
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if not errorlevel 1 goto :launch

echo.
echo [UYARI] Mevcut Python surumu ile PySide6 kurulamadi. Uyumlu Python 3.12 ile tekrar deneniyor...
rmdir /s /q .venv >nul 2>nul
set "PY_EXE="
call "%~dp0scripts\ensure_python.bat" --force-312
if errorlevel 1 goto :fail_pause
if not defined PY_EXE goto :fail_pause

"%PY_EXE%" -m venv .venv
if errorlevel 1 (
    echo [HATA] Python 3.12 ile sanal ortam olusturulamadi.
    goto :fail_pause
)
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul 2>nul
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo [HATA] Bagimliliklar yuklenemedi. Internet baglantinizi kontrol edin.
    goto :fail_pause
)

:launch
echo LinguaPop baslatiliyor...
start "" ".venv\Scripts\pythonw.exe" "run.py"
endlocal
exit /b 0

:fail_pause
pause
endlocal
exit /b 1
