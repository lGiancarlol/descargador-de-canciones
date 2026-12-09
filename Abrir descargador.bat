@echo off
setlocal
cd /d "%~dp0"

set "VENV_OK="
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -c "import yt_dlp" >nul 2>nul && set "VENV_OK=1"
)

if not defined VENV_OK (
  echo.
  echo  El entorno no esta instalado o proviene de otra PC.
  echo  Ejecutando Instalar.bat para prepararlo automaticamente...
  echo.
  call "%~dp0Instalar.bat"
  ".venv\Scripts\python.exe" -c "import yt_dlp" >nul 2>nul || exit /b 1
)

if exist ".venv\Scripts\pythonw.exe" (
  start "" ".venv\Scripts\pythonw.exe" "%~dp0descargador.pyw"
) else (
  start "" ".venv\Scripts\python.exe" "%~dp0descargador.pyw"
)
