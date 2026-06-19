@echo off
title Installation complète - Glunch Food POS
color 0E
cls
echo.
echo  ============================================
echo   INSTALLATION COMPLÈTE - Glunch Food POS
echo   (Executer en tant qu ADMINISTRATEUR)
echo  ============================================
echo.

:: Detecter architecture
if exist "%PROGRAMFILES(X86)%" (
    set URL=https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe
    echo  Architecture : 64 bits
) else (
    set URL=https://www.python.org/ftp/python/3.11.9/python-3.11.9.exe
    echo  Architecture : 32 bits
)

:: Verifier si deja installe
python --version >nul 2>&1
if %errorlevel% == 0 (
    echo  Python deja installe - passage aux dependances...
    goto :deps
)

echo  Telechargement de Python 3.11...
powershell -Command "& { [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri '%URL%' -OutFile '%TEMP%\python_setup.exe' -UseBasicParsing }"

if not exist "%TEMP%\python_setup.exe" (
    echo  ERREUR telechargement. Verifiez internet.
    pause & exit /b 1
)

echo  Installation de Python...
"%TEMP%\python_setup.exe" /quiet InstallAllUsers=1 PrependPath=1 Include_test=0 Include_pip=1
del "%TEMP%\python_setup.exe"

:: Rafraichir les variables d'environnement
call refreshenv >nul 2>&1
set PATH=%PATH%;%LOCALAPPDATA%\Programs\Python\Python311;%LOCALAPPDATA%\Programs\Python\Python311\Scripts
set PATH=%PATH%;C:\Python311;C:\Python311\Scripts

:deps
echo.
echo  Installation des dependances...
python -m pip install --upgrade pip --quiet
python -m pip install flask openpyxl pywin32 --quiet

echo.
echo  Configuration pywin32 pour l impression...
:: Copier les DLL pywin32 dans System32 (nécessaire pour impression)
for /d %%i in ("%LOCALAPPDATA%\Programs\Python\Python311\Lib\site-packages\pywin32_system32") do (
    copy "%%i\*.dll" "%SystemRoot%\System32\" /y >nul 2>&1
)
for /d %%i in ("C:\Python311\Lib\site-packages\pywin32_system32") do (
    copy "%%i\*.dll" "%SystemRoot%\System32\" /y >nul 2>&1
)
python -c "import pywin32_bootstrap" >nul 2>&1
python Scripts\pywin32_postinstall.py -install >nul 2>&1
python -m pywin32_postinstall -install >nul 2>&1

:: Test impression
python -c "import win32print; print('[OK] Impression OK'); print('Imprimantes:', [p[2] for p in win32print.EnumPrinters(2)])"

echo.
echo  ============================================
echo   Installation terminee !
echo   Lancez maintenant DEMARRER.bat
echo  ============================================
echo.
pause
