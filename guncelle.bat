@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"

echo LinguaPop GitHub'dan guncelleniyor...
echo ^(Kelime defteriniz, ayarlariniz ve kurulu kutuphaneler korunur^)
echo.

taskkill /IM LinguaPop.exe /F >nul 2>nul
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe'\" | Where-Object { $_.CommandLine -like '*run.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }" >nul 2>nul
timeout /t 1 /nobreak >nul

set "TMP_ZIP=%TEMP%\linguapop_manual_update.zip"
set "TMP_DIR=%TEMP%\linguapop_manual_extract"

powershell -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri 'https://github.com/nvztsk/linguapop/archive/refs/heads/main.zip' -OutFile '%TMP_ZIP%' -UseBasicParsing; if (Test-Path '%TMP_DIR%') { Remove-Item '%TMP_DIR%' -Recurse -Force }; Expand-Archive -Path '%TMP_ZIP%' -DestinationPath '%TMP_DIR%' -Force"
if errorlevel 1 (
    echo [HATA] GitHub'dan guncelleme indirilemedi. Internet baglantinizi kontrol edin.
    pause
    exit /b 1
)

robocopy "%TMP_DIR%\linguapop-main" "%~dp0." /E /XD .venv .git dist build __pycache__ >nul
del /f /q "%TMP_ZIP%" >nul 2>nul
rmdir /s /q "%TMP_DIR%" >nul 2>nul

echo.
echo [TAMAM] Guncelleme bitti! LinguaPop yeniden baslatiliyor...
call "%~dp0baslat.bat"
endlocal
