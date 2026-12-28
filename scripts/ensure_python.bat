@echo off
setlocal EnableExtensions

set "FORCE_312=0"
if /I "%~1"=="--force-312" set "FORCE_312=1"

set "FOUND_PY="
if "%FORCE_312%"=="1" (
    call :detect_python_312
) else (
    call :detect_python
)
if defined FOUND_PY goto :done

echo.
if "%FORCE_312%"=="1" (
    echo [BILGI] Uyumlu Python 3.12 indiriliyor ve kuruluyor ^(1-2 dakika surebilir^)...
) else (
    echo [BILGI] Bilgisayarda uyumlu Python 3.10+ bulunamadi.
    echo [BILGI] Python 3.12 otomatik olarak indiriliyor ve kuruluyor ^(1-2 dakika surebilir^)...
)
echo.

where winget >nul 2>nul
if not errorlevel 1 (
    echo [1/2] winget ile Python 3.12 kuruluyor...
    winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements
    if "%FORCE_312%"=="1" (
        call :detect_python_312
    ) else (
        call :detect_python
    )
    if defined FOUND_PY goto :done
)

echo [2/2] Resmi python.org kurulum dosyasi indiriliyor ve kuruluyor...
powershell -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; $arch = $env:PROCESSOR_ARCHITECTURE; if ($arch -eq 'ARM64') { $fn = 'python-3.12.8-arm64.exe' } elseif ($arch -eq 'x86') { $fn = 'python-3.12.8.exe' } else { $fn = 'python-3.12.8-amd64.exe' }; $url = 'https://www.python.org/ftp/python/3.12.8/' + $fn; $out = Join-Path $env:TEMP $fn; Write-Host ('Indiriliyor: ' + $url); Invoke-WebRequest -Uri $url -OutFile $out -UseBasicParsing; Write-Host 'Sessiz kurulum yapiliyor, lutfen pencereyi kapatmayin...'; $p = Start-Process -FilePath $out -ArgumentList '/quiet InstallAllUsers=0 PrependPath=1 Include_pip=1 Include_test=0 Include_launcher=1' -Wait -PassThru; Remove-Item $out -Force -ErrorAction SilentlyContinue; exit $p.ExitCode"

if "%FORCE_312%"=="1" (
    call :detect_python_312
) else (
    call :detect_python
)
if defined FOUND_PY goto :done

echo.
echo [HATA] Python 3.12 otomatik kurulamadi.
echo Internet baglantinizi kontrol edip tekrar deneyin veya https://www.python.org/downloads/ adresinden manuel kurun.
endlocal
exit /b 1

:detect_python_312
call :try_py_launcher -3.12
if defined FOUND_PY exit /b 0
call :check_py "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if defined FOUND_PY exit /b 0
call :check_py "%LOCALAPPDATA%\Python\pythoncore-3.12-64\python.exe"
if defined FOUND_PY exit /b 0
call :check_py "%ProgramFiles%\Python312\python.exe"
exit /b 0

:detect_python
call :try_py_launcher -3.12
if defined FOUND_PY exit /b 0
call :try_py_launcher -3.13
if defined FOUND_PY exit /b 0
call :try_py_launcher -3.11
if defined FOUND_PY exit /b 0
call :try_py_launcher -3.10
if defined FOUND_PY exit /b 0
call :try_py_launcher -3
if defined FOUND_PY exit /b 0

for /f "usebackq delims=" %%I in (`where python 2^>nul`) do call :check_py "%%~I"
if defined FOUND_PY exit /b 0

call :check_py "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if defined FOUND_PY exit /b 0
call :check_py "%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
if defined FOUND_PY exit /b 0
call :check_py "%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
if defined FOUND_PY exit /b 0
call :check_py "%LOCALAPPDATA%\Programs\Python\Python310\python.exe"
if defined FOUND_PY exit /b 0
call :check_py "%LOCALAPPDATA%\Python\pythoncore-3.12-64\python.exe"
if defined FOUND_PY exit /b 0
call :check_py "%LOCALAPPDATA%\Python\pythoncore-3.13-64\python.exe"
if defined FOUND_PY exit /b 0
call :check_py "%ProgramFiles%\Python312\python.exe"
if defined FOUND_PY exit /b 0
call :check_py "%ProgramFiles%\Python313\python.exe"
if defined FOUND_PY exit /b 0
call :check_py "%ProgramFiles%\Python311\python.exe"
if defined FOUND_PY exit /b 0
call :check_py "%ProgramFiles%\Python310\python.exe"
exit /b 0

:try_py_launcher
if defined FOUND_PY exit /b 0
set "FOUND_CAND="
py %~1 -c "import sys; print(sys.executable)" > "%TEMP%\_lp_py.tmp" 2>nul
if not exist "%TEMP%\_lp_py.tmp" exit /b 0
set /p FOUND_CAND=<"%TEMP%\_lp_py.tmp"
del /f /q "%TEMP%\_lp_py.tmp" >nul 2>nul
if defined FOUND_CAND call :check_py "%FOUND_CAND%"
exit /b 0

:check_py
if defined FOUND_PY exit /b 0
if "%~1"=="" exit /b 0
if not exist "%~1" exit /b 0
"%~1" -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
if not errorlevel 1 set "FOUND_PY=%~1"
exit /b 0

:done
echo [TAMAM] Python hazir: %FOUND_PY%
endlocal & set "PY_EXE=%FOUND_PY%"
exit /b 0
