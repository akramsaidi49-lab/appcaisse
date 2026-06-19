@echo off
title FastFood POS - Serveur
color 0A
cls

:: ---- Trouver l'IP locale ----
set IP=127.0.0.1
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /r /c:"IPv4.*192\." /c:"IPv4.*10\." /c:"IPv4.*172\."') do (
    set IP=%%a
    goto :trouve
)
:trouve
set IP=%IP: =%

echo.
echo  ================================================
echo    FastFood POS - Serveur Web ACTIF
echo    Developpe par AKRAM SAIDI - 0671041101
echo  ================================================
echo.
echo    Acces depuis CE PC :
echo    http://localhost:5000
echo.
echo    Acces depuis TELEPHONE (meme WiFi) :
echo    http://%IP%:5000
echo.
echo    Comptes :
echo    Gerant      : gerant  / 1234
echo    Vendeur     : vendeur / 0000
echo    Super Admin : superadmin / admin2024
echo.
echo    NE PAS FERMER CETTE FENETRE
echo  ================================================
echo.

:: ---- Ouvrir le navigateur apres 2 secondes ----
timeout /t 2 >nul
start "" "http://localhost:5000"

:: ---- Lancer Flask ----
python app.py

:: Si erreur
echo.
echo  [ERREUR] Le serveur s'est arrete.
echo  Verifiez que Flask est installe : pip install flask
echo.
pause
