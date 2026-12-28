@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    call "%~dp0scripts\ensure_python.bat"
    if errorlevel 1 (
        pause
        exit /b 1
    )

    echo LinguaPop ilk kez hazirlaniyor ^(sanal ortam olusturuluyor^)...
    "%PY_EXE%" -m venv .venv
    if errorlevel 1 (
        echo [HATA] Sanal ortam olusturulamadi.
        pause
        exit /b 1
    )
)

".venv\Scripts\python.exe" -c "import PySide6" >nul 2>nul
if errorlevel 1 (
    echo Gerekli kutuphane ^(PySide6^) indiriliyor ve kuruluyor, lutfen bekleyin...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [HATA] Bagimliliklar yuklenemedi. Internet baglantinizi kontrol edin.
        pause
        exit /b 1
    )
)

echo LinguaPop baslatiliyor...
start "" ".venv\Scripts\pythonw.exe" "run.py"
endlocal
