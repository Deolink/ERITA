@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0"
rem Doppiaggio del filmato iniziale (TEST). Usa il Python che ERITA.cmd ha gia' installato.
set "ERITA_PY="
if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" set "ERITA_PY=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
if not defined ERITA_PY (
  where py >nul 2>nul && set "ERITA_PY=py -3.13"
)
if not defined ERITA_PY (
  echo Python 3.13 non trovato: avvia prima ERITA.cmd una volta, poi riprova.
  pause
  exit /b 1
)
echo ERITA - filmato iniziale in italiano (TEST)
echo -------------------------------------------
echo  1 = installa il filmato doppiato
echo  2 = ripristina il filmato originale
echo  3 = mostra lo stato
set /p "SCELTA=Scelta (1/2/3): "
set "AZIONE="
if "%SCELTA%"=="1" set "AZIONE=installa"
if "%SCELTA%"=="2" set "AZIONE=ripristina"
if "%SCELTA%"=="3" set "AZIONE=stato"
if not defined AZIONE (
  echo Scelta non valida.
  pause
  exit /b 1
)
%ERITA_PY% -I "%~dp0installa_filmato.py" %AZIONE% %1
pause
