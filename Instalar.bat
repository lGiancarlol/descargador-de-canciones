@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title Instalador - Descargador de canciones

echo.
echo  === Instalador del Descargador de canciones ===
echo.
echo  Se instalara o reparara lo que falte: Python, FFmpeg, Node.js y yt-dlp.
echo  Puede tardar unos minutos. No cierres esta ventana.
echo.

set "TIENE_WINGET="
where winget >nul 2>nul && set "TIENE_WINGET=1"

rem ---------- 1. Python ----------
set "PY_EXE="
set "PY_ARG="

py -3 -c "import sys" >nul 2>nul && (
  set "PY_EXE=py"
  set "PY_ARG=-3"
)

if not defined PY_EXE (
  for /f "delims=" %%P in ('where python 2^>nul') do (
    if not defined PY_EXE (
      echo "%%P" | find /i "WindowsApps" >nul || (
        "%%P" -c "import sys" >nul 2>nul && set "PY_EXE=%%P"
      )
    )
  )
)

if not defined PY_EXE (
  for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*" "%ProgramFiles%\Python3*") do (
    if not defined PY_EXE if exist "%%~D\python.exe" (
      "%%~D\python.exe" -c "import sys" >nul 2>nul && set "PY_EXE=%%~D\python.exe"
    )
  )
)

if not defined PY_EXE (
  if defined TIENE_WINGET (
    echo  [1/4] Instalando Python 3.12...
    winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
    if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
      set "PY_EXE=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    ) else (
      py -3 -c "import sys" >nul 2>nul && (
        set "PY_EXE=py"
        set "PY_ARG=-3"
      )
    )
  )
)

if not defined PY_EXE (
  echo.
  echo  No se pudo encontrar ni instalar Python automaticamente.
  echo  Instalalo desde https://www.python.org/downloads/ marcando "Add python.exe to PATH"
  echo  y vuelve a ejecutar Instalar.bat.
  echo.
  pause
  exit /b 1
)
echo  [1/4] Python listo.

rem ---------- 2. Entorno virtual (.venv) con yt-dlp ----------
set "VENV_OK="
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -c "import sys, venv" >nul 2>nul && set "VENV_OK=1"
)

if not defined VENV_OK (
  if exist ".venv" (
    echo  [2/4] Detectado entorno de otra PC o danado; recreando .venv...
    rmdir /s /q ".venv" >nul 2>nul
  ) else (
    echo  [2/4] Preparando entorno de Python...
  )
  if defined PY_ARG (
    "%PY_EXE%" %PY_ARG% -m venv ".venv"
  ) else (
    "%PY_EXE%" -m venv ".venv"
  )
)

".venv\Scripts\python.exe" -c "import sys" >nul 2>nul
if errorlevel 1 (
  echo.
  echo  No se pudo crear el entorno de Python en esta PC.
  echo.
  pause
  exit /b 1
)

".venv\Scripts\python.exe" -m pip --version >nul 2>nul
if errorlevel 1 (
  echo  [2/4] Inicializando pip...
  ".venv\Scripts\python.exe" -m ensurepip --upgrade >nul 2>nul
)

echo  [2/4] Instalando / actualizando yt-dlp...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -U -r requirements.txt
if errorlevel 1 (
  echo.
  echo  No se pudo instalar yt-dlp. Revisa tu conexion a internet y vuelve a intentarlo.
  echo.
  pause
  exit /b 1
)

rem ---------- 3. FFmpeg (convierte a MP3 y agrega portadas) ----------
set "FFMPEG_OK="
where ffmpeg >nul 2>nul && set "FFMPEG_OK=1"
if not defined FFMPEG_OK if exist "%LOCALAPPDATA%\Microsoft\WinGet\Links\ffmpeg.exe" set "FFMPEG_OK=1"
if not defined FFMPEG_OK (
  for /d %%D in ("%LOCALAPPDATA%\Microsoft\WinGet\Packages\Gyan.FFmpeg*") do (
    for /r "%%~D" %%F in (ffmpeg.exe) do set "FFMPEG_OK=1"
  )
)

if not defined FFMPEG_OK (
  if defined TIENE_WINGET (
    echo  [3/4] Instalando FFmpeg...
    winget install -e --id Gyan.FFmpeg --accept-package-agreements --accept-source-agreements
  ) else (
    echo  [3/4] AVISO: falta FFmpeg y esta PC no tiene winget. Instalalo desde https://www.gyan.dev/ffmpeg/builds/
  )
) else (
  echo  [3/4] FFmpeg listo.
)

rem ---------- 4. Node.js (lo necesita YouTube) ----------
set "NODE_OK="
where node >nul 2>nul && set "NODE_OK=1"
if not defined NODE_OK if exist "%ProgramFiles%\nodejs\node.exe" set "NODE_OK=1"
if not defined NODE_OK if exist "%LOCALAPPDATA%\Programs\nodejs\node.exe" set "NODE_OK=1"

if not defined NODE_OK (
  if defined TIENE_WINGET (
    echo  [4/4] Instalando Node.js...
    winget install -e --id OpenJS.NodeJS.LTS --accept-package-agreements --accept-source-agreements
  ) else (
    echo  [4/4] AVISO: falta Node.js y esta PC no tiene winget. Instalalo desde https://nodejs.org/
  )
) else (
  echo  [4/4] Node.js listo.
)

rem ---------- Acceso directo en el escritorio ----------
powershell -NoProfile -ExecutionPolicy Bypass -Command "$dir=(Get-Location).Path; $s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Descargador de canciones.lnk'); $s.TargetPath=(Join-Path $dir 'Abrir descargador.bat'); $s.WorkingDirectory=$dir; $ico=(Join-Path $dir 'ui\app.ico'); if (Test-Path $ico) { $s.IconLocation=$ico+',0' }; $s.WindowStyle=7; $s.Save()" >nul 2>nul

echo.
echo  === Todo listo ===
echo  Tienes un acceso directo "Descargador de canciones" en el escritorio.
echo  Ya puedes abrirlo sin necesidad de reiniciar.
echo.
pause
