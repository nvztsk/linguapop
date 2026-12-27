@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

set "PY_CMD="
where py >nul 2>nul && set "PY_CMD=py -3"
if not defined PY_CMD (
    where python >nul 2>nul && set "PY_CMD=python"
)

if not defined PY_CMD (
    echo [HATA] Python 3 bulunamadi.
    echo Lutfen https://www.python.org/downloads/ adresinden Python 3.10+ kurun
    echo ve kurulumda "Add Python to PATH" secenegini isaretleyin.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo LinguaPop ilk kez hazirlaniyor ^(sanal ortam olusturuluyor^)...
    %PY_CMD% -m venv .venv
    if errorlevel 1 (
        echo [HATA] Sanal ortam olusturulamadi.
        pause
        exit /b 1
    )
    echo Gerekli kutuphane ^(PySide6^) yukleniyor, lutfen bekleyin...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [HATA] Bagimliliklar yuklenemedi. Internet baglantinizi kontrol edin.
        pause
        exit /b 1
    )
)

echo LinguaPop baslatiliyor... ^(Sistem tepsisinde calisacak^)
start "" ".venv\Scripts\pythonw.exe" "run.py"
endlocal
