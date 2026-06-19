@echo off
title Glunch Food POS - Demarrage
color 0A
cls

echo.
echo  ============================================
echo   GLUNCH FOOD POS - Demarrage en cours...
echo  ============================================
echo.

set DIR=%~dp0
set PYTHON_LOCAL=%DIR%python_portable\python.exe

:: ── 1. Chercher Python portable local ─────────────────────────────────────
if exist "%PYTHON_LOCAL%" (
    echo  [OK] Python portable detecte
    set PYTHON=%PYTHON_LOCAL%
    set PIP=%DIR%python_portable\Scripts\pip.exe
    goto :verif_deps
)

:: ── 2. Chercher Python systeme ─────────────────────────────────────────────
python --version >nul 2>&1
if %errorlevel% == 0 (
    set PYTHON=python
    set PIP=pip
    echo  [OK] Python systeme detecte
    goto :verif_deps
)

py --version >nul 2>&1
if %errorlevel% == 0 (
    set PYTHON=py
    set PIP=pip
    echo  [OK] Python systeme detecte
    goto :verif_deps
)

:: ── 3. Telecharger Python embedded ────────────────────────────────────────
echo  [..] Python non trouve - Telechargement automatique...

powershell -Command "& { [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri 'https://www.python.org/ftp/python/3.11.9/python-3.11.9-embed-amd64.zip' -OutFile '%DIR%_py.zip' -UseBasicParsing }"

if not exist "%DIR%_py.zip" (
    echo.
    echo  ERREUR: Impossible de telecharger Python.
    echo  Lancez INSTALLER_PYTHON.bat en Administrateur puis reessayez.
    pause
    exit /b 1
)

echo  Extraction Python...
powershell -Command "Expand-Archive -Path '%DIR%_py.zip' -DestinationPath '%DIR%python_portable' -Force"
del "%DIR%_py.zip"

:: Activer les imports site-packages
echo import site>> "%DIR%python_portable\python311._pth"

:: Installer pip
echo  Installation pip...
powershell -Command "& { [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri 'https://bootstrap.pypa.io/get-pip.py' -OutFile '%DIR%get-pip.py' -UseBasicParsing }"
"%DIR%python_portable\python.exe" "%DIR%get-pip.py" --no-warn-script-location
del "%DIR%get-pip.py"

set PYTHON=%DIR%python_portable\python.exe
set PIP=%DIR%python_portable\Scripts\pip.exe

:verif_deps
:: ── 4. Verifier et installer les dependances ───────────────────────────────
echo  Verification des dependances...

"%PYTHON%" -c "import flask" >nul 2>&1
if %errorlevel% neq 0 (
    echo  Installation Flask...
    "%PYTHON%" -m pip install flask --quiet --no-warn-script-location
)

"%PYTHON%" -c "import openpyxl" >nul 2>&1
if %errorlevel% neq 0 (
    echo  Installation openpyxl...
    "%PYTHON%" -m pip install openpyxl --quiet --no-warn-script-location
)

:: pywin32 : installation + post-install obligatoire
"%PYTHON%" -c "import win32print" >nul 2>&1
if %errorlevel% neq 0 (
    echo  Installation pywin32...
    "%PYTHON%" -m pip install pywin32 --quiet --no-warn-script-location

    :: POST-INSTALL pywin32 indispensable sinon l'impression ne marche pas
    echo  Configuration pywin32 (post-install)...
    for /d %%i in ("%PYTHON%\..\Lib\site-packages\pywin32_system32") do (
        copy "%%i\*.dll" "%SystemRoot%\System32\" >nul 2>&1
    )
    "%PYTHON%" "%PYTHON%\..\Scripts\pywin32_postinstall.py" -install >nul 2>&1
    "%PYTHON%" -c "import win32api, win32print; print('[OK] pywin32 OK')" 2>&1
)

:: ── 5. Lancer le serveur ───────────────────────────────────────────────────
echo.
echo  ============================================
echo   GLUNCH FOOD POS - Pret ! Demarrage en cours...
echo  ============================================
echo.

start "" /min cmd /c "timeout /t 3 /nobreak >nul && start http://localhost:5000"

cd /d "%DIR%"
"%PYTHON%" app.py

echo.
echo  Serveur arrete.
pause
