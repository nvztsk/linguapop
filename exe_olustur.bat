@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Once baslat.bat ile kurulumu yapin veya Python ortamini olusturun...
    call "%~dp0baslat.bat"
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
