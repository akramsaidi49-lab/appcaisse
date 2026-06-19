@echo off
title FastFood POS - Installation
color 1F
cls

echo.
echo  ============================================
echo    FastFood POS - Installation automatique
echo    Developpe par AKRAM SAIDI - 0671041101
echo  ============================================
echo.

:: ---- Verifier Python ----
python --version >nul 2>&1
if errorlevel 1 (
    echo  [!] Python n'est pas installe sur ce PC.
    echo.
    echo  Telechargement de Python en cours...
    echo  Suivez les etapes et cochez "Add Python to PATH"
    echo.
    start https://www.python.org/downloads/
    echo  Apres l'installation de Python,
    echo  relancez ce fichier INSTALLER.bat
    echo.
    pause
    exit
)

echo  [OK] Python detecte.
python --version
echo.

:: ---- Installer Flask ----
echo  Installation de Flask (serveur web)...
pip install flask --quiet
if errorlevel 1 (
    echo  [ERREUR] Impossible d'installer Flask.
    echo  Verifiez votre connexion internet.
    pause
    exit
)
echo  [OK] Flask installe.
echo.

:: ---- Creer raccourci Bureau ----
echo  Creation du raccourci sur le Bureau...
powershell -Command ^
  "$s = (New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop') + '\FastFood POS.lnk');" ^
  "$s.TargetPath = '%~dp0LANCER.bat';" ^
  "$s.WorkingDirectory = '%~dp0';" ^
  "$s.Description = 'FastFood POS - Caisse Enregistreuse';" ^
  "$s.Save()"
echo  [OK] Raccourci cree sur le Bureau.
echo.

:: ---- Creer raccourci Demarrage ----
echo  Ajout au demarrage automatique de Windows...
powershell -Command ^
  "$s = (New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Startup') + '\FastFood POS.lnk');" ^
  "$s.TargetPath = '%~dp0LANCER.bat';" ^
  "$s.WorkingDirectory = '%~dp0';" ^
  "$s.Save()"
echo  [OK] Demarrage automatique configure.
echo.

echo  ============================================
echo    Installation terminee avec succes !
echo.
echo    Double-cliquez sur "FastFood POS"
echo    sur votre Bureau pour demarrer.
echo  ============================================
echo.
pause
