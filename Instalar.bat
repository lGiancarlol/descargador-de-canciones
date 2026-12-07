@echo off
setlocal
cd /d "%~dp0"
title Instalador - Descargador de canciones
echo.
echo  === Instalador del Descargador de canciones ===
echo.
echo  Se instalara lo que falte: Python, FFmpeg, Node.js y yt-dlp.
echo  Puede tardar unos minutos. No cierres esta ventana.
echo.

rem ---------- 1. Python ----------
set "PY="
py -3 -c "import sys" >nul 2>nul && set "PY=py -3"
if not defined PY python -c "import sys" >nul 2>nul && set "PY=python"
if not defined PY (
  echo  [1/4] Instalando Python...
  winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
  if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set "PY="%LOCALAPPDATA%\Programs\Python\Python312\python.exe""
)
if not defined PY (
  echo.
  echo  No se pudo instalar Python automaticamente.
  echo  Instalalo desde https://www.python.org/downloads/ y vuelve a ejecutar Instalar.bat
  pause
  exit /b 1
)
echo  [1/4] Python listo.

rem ---------- 2. Entorno con yt-dlp ----------
if not exist ".venv\Scripts\python.exe" (
  echo  [2/4] Preparando el entorno...
  %PY% -m venv .venv
)
if not exist ".venv\Scripts\python.exe" (
  echo.
  echo  No se pudo crear el entorno de Python.
  pause
  exit /b 1
)
echo  [2/4] Instalando / actualizando yt-dlp...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -U -r requirements.txt
if errorlevel 1 (
  echo.
  echo  No se pudo instalar yt-dlp. Revisa tu conexion a internet y vuelve a intentarlo.
  pause
  exit /b 1
)

rem ---------- 3. FFmpeg (convierte a MP3) ----------
set "REINICIAR="
where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo  [3/4] Instalando FFmpeg...
  winget install -e --id Gyan.FFmpeg --accept-package-agreements --accept-source-agreements
  set "REINICIAR=1"
) else (
  echo  [3/4] FFmpeg listo.
)

rem ---------- 4. Node.js (lo necesita YouTube) ----------
where node >nul 2>nul
if errorlevel 1 (
  echo  [4/4] Instalando Node.js...
  winget install -e --id OpenJS.NodeJS.LTS --accept-package-agreements --accept-source-agreements
  set "REINICIAR=1"
) else (
  echo  [4/4] Node.js listo.
)

rem ---------- Acceso directo en el escritorio ----------
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Descargador de canciones.lnk'); $s.TargetPath='%~dp0Abrir descargador.bat'; $s.WorkingDirectory='%~dp0'; $s.WindowStyle=7; $s.Save()" >nul 2>nul

echo.
echo  === Todo listo ===
echo  Tienes un acceso directo "Descargador de canciones" en el escritorio.
if defined REINICIAR (
  echo.
  echo  IMPORTANTE: se instalaron programas nuevos. Reinicia el PC antes de usarlo.
)
echo.
pause
