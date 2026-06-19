@echo off
title Arreter FastFood POS
echo Arret du serveur FastFood POS...
taskkill /f /im python.exe >nul 2>&1
echo Serveur arrete.
timeout /t 2 >nul
