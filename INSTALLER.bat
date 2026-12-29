@echo off
chcp 65001 >nul
title MediaExtract - Installation
cd /d "%~dp0"
echo.
echo  ==========================================================
echo    MediaExtract - Installation (une seule fois)
echo    Cette fenetre se ferme a la fin. L'application, elle,
echo    ne montrera plus JAMAIS d'invite de commande.
echo  ==========================================================
echo.

REM 1. Trouver un Python complet (3.13 en priorite)
set "PY="
for %%V in (3.13 3.12 3.14) do (
  if not defined PY (
    py -%%V -c "import encodings, venv" >nul 2>&1 && set "PY=py -%%V"
  )
)
if not defined PY (
  python -c "import encodings, venv" >nul 2>&1 && set "PY=python"
)
if not defined PY (
  echo  [!] Python 3.12+ introuvable. Installez-le depuis https://www.python.org
  echo      ^(cochez "Add python.exe to PATH"^), puis relancez INSTALLER.bat
  pause
  exit /b 1
)
echo  [1/4] Python : %PY%

REM 2. Environnement dedie
if not exist ".venv\Scripts\pythonw.exe" (
  echo  [2/4] Creation de l'environnement .venv ...
  %PY% -m venv .venv || (echo  [!] Echec creation .venv & pause & exit /b 1)
) else (
  echo  [2/4] Environnement .venv deja present
)

REM 3. Dependances
echo  [3/4] Installation des composants (1 a 3 minutes)...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q --upgrade pip
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt || (echo  [!] Echec pip - verifiez Internet & pause & exit /b 1)
".venv\Scripts\python.exe" -m pip uninstall -y -q pycryptodomex >nul 2>&1

REM 4. Raccourcis Bureau + menu Demarrer
echo  [4/4] Creation des raccourcis...
".venv\Scripts\python.exe" -c "import launcher; print('  Raccourcis OK' if launcher.create_shortcuts() else '  Raccourcis : echec')"

where node >nul 2>&1 || echo  [i] Conseil : installez Node.js (https://nodejs.org) - YouTube en a besoin pour certaines videos.
where ffmpeg >nul 2>&1 || echo  [i] Conseil : installez FFmpeg (winget install Gyan.FFmpeg) pour la fusion, la conversion et la compression.

echo.
echo  Termine ! Lancez MediaExtract avec l'icone "MediaExtract" du Bureau.
echo.
start "" ".venv\Scripts\pythonw.exe" "%~dp0MediaExtract.pyw"
timeout /t 6 >nul
