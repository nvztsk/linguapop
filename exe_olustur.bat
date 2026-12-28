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

    echo Sanal ortam olusturuluyor...
    "%PY_EXE%" -m venv .venv
    if errorlevel 1 (
        echo [HATA] Sanal ortam olusturulamadi.
        pause
        exit /b 1
    )
)

".venv\Scripts\python.exe" -c "import PySide6" >nul 2>nul
if errorlevel 1 (
    echo Gerekli kutuphane ^(PySide6^) indiriliyor ve kuruluyor...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [HATA] Bagimliliklar yuklenemedi. Internet baglantinizi kontrol edin.
        pause
        exit /b 1
    )
)

".venv\Scripts\python.exe" -c "import PyInstaller" >nul 2>nul
if errorlevel 1 (
    echo PyInstaller indiriliyor ve kuruluyor...
    ".venv\Scripts\python.exe" -m pip install --upgrade pyinstaller
    if errorlevel 1 (
        echo [HATA] PyInstaller yuklenemedi.
        pause
        exit /b 1
    )
)

echo Tek dosya LinguaPop.exe olusturuluyor ^(1-2 dakika surebilir^)...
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
echo Bu .exe dosyasini Python olmayan baska Windows bilgisayarlarda da direkt calistirabilirsiniz.
explorer.exe "%~dp0dist"
pause
endlocal
