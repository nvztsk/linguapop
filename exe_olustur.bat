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
    echo [HATA] Python 3 bulunamadi. https://www.python.org/downloads/ adresinden kurun.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo Sanal ortam olusturuluyor ve PySide6 kuruluyor...
    %PY_CMD% -m venv .venv
    if errorlevel 1 (
        echo [HATA] Sanal ortam olusturulamadi.
        pause
        exit /b 1
    )
    ".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [HATA] Bagimliliklar yuklenemedi.
        pause
        exit /b 1
    )
)

echo PyInstaller kuruluyor...
".venv\Scripts\python.exe" -m pip install --upgrade pyinstaller

echo Tek dosya LinguaPop.exe olusturuluyor...
".venv\Scripts\pyinstaller.exe" ^
    --noconfirm ^
    --clean ^
    --onefile ^
    --windowed ^
    --name "LinguaPop" ^
    --collect-submodules PySide6.QtMultimedia ^
    run.py

if errorlevel 1 (
    echo [HATA] EXE olusturulamadi.
    pause
    exit /b 1
)

echo.
echo Basarili! Uygulamaniz hazir: dist\LinguaPop.exe
echo Bu .exe dosyasini dilediginiz klasore tasiyip cift tiklayarak calistirabilirsiniz.
explorer.exe "%~dp0dist"
pause
endlocal
