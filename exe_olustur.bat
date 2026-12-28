@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"

set "PIP_OPTS=--default-timeout=120 --retries 10 --prefer-binary"

if exist ".venv\Scripts\python.exe" goto :check_deps

set "PY_EXE="
call "%~dp0scripts\ensure_python.bat"
if errorlevel 1 goto :fail_pause
if not defined PY_EXE goto :fail_pause

echo Sanal ortam olusturuluyor...
"%PY_EXE%" -m venv .venv
if errorlevel 1 (
    echo [HATA] Sanal ortam olusturulamadi.
    goto :fail_pause
)

:check_deps
".venv\Scripts\python.exe" -c "import PySide6" >nul 2>nul
if not errorlevel 1 goto :check_pyinstaller

echo Gerekli kutuphane ^(PySide6^) indiriliyor ve kuruluyor ^(yaklasik 1-2 dakika^)...
".venv\Scripts\python.exe" -m pip install %PIP_OPTS% -r requirements.txt
if not errorlevel 1 goto :check_pyinstaller

".venv\Scripts\python.exe" -c "import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) else 1)" >nul 2>nul
if not errorlevel 1 (
    echo.
    echo [UYARI] Indirme zaman asimina ugradi veya baglanti koptu. Tekrar deneniyor...
    ".venv\Scripts\python.exe" -m pip install %PIP_OPTS% -r requirements.txt
    if not errorlevel 1 goto :check_pyinstaller
    echo [HATA] PySide6 indirilemedi. Internet baglantinizi kontrol edip exe_olustur.bat dosyasini tekrar calistirin.
    goto :fail_pause
)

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
".venv\Scripts\python.exe" -m pip install %PIP_OPTS% -r requirements.txt
if errorlevel 1 (
    echo [HATA] Bagimliliklar yuklenemedi. Internet baglantinizi kontrol edip tekrar deneyin.
    goto :fail_pause
)

:check_pyinstaller
".venv\Scripts\python.exe" -c "import PyInstaller" >nul 2>nul
if not errorlevel 1 goto :build_exe

echo PyInstaller indiriliyor ve kuruluyor...
".venv\Scripts\python.exe" -m pip install %PIP_OPTS% --upgrade pyinstaller
if errorlevel 1 (
    echo [HATA] PyInstaller yuklenemedi. Internet baglantinizi kontrol edip tekrar deneyin.
    goto :fail_pause
)

:build_exe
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
    goto :fail_pause
)

echo.
echo Basarili! Uygulamaniz hazir: dist\LinguaPop.exe
echo Bu .exe dosyasini Python olmayan baska Windows bilgisayarlarda da direkt calistirabilirsiniz.
explorer.exe "%~dp0dist"
pause
endlocal
exit /b 0

:fail_pause
pause
endlocal
exit /b 1
