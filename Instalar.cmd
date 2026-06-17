@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
echo ============================================
echo   Instalando Guias Profes
echo ============================================
echo.

:: --- Comprobar Python ---
where python >nul 2>&1
if errorlevel 1 (
  echo [ERROR] No se encontro "python" en el PATH.
  echo Instala Python 3.12 desde https://www.python.org/downloads/
  echo y MARCA "Add python.exe to PATH". Luego vuelve a ejecutar este archivo.
  echo.
  pause
  exit /b 1
)
python --version
echo.

echo [1/5] Creando entorno virtual...
python -m venv .venv
if errorlevel 1 ( echo [ERROR] No se pudo crear el entorno virtual. & pause & exit /b 1 )

echo [2/5] Instalando paqueteria de Python...
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\pip install -r requirements.txt
if errorlevel 1 ( echo [ERROR] Fallo la instalacion de paquetes Python. & pause & exit /b 1 )

echo [3/5] Preparando archivo .env...
if not exist .env copy .env.example .env >nul

echo [4/5] Creando base de datos + datos demo...
.venv\Scripts\python -m scripts.seed
if errorlevel 1 ( echo [AVISO] El seed fallo; revisa el mensaje de arriba. )

echo [5/5] Verificando el motor (sin usar la API)...
.venv\Scripts\python -m scripts._smoke_check

if not exist logs mkdir logs

echo.
echo === Instalando puente WhatsApp (Node) ===
where npm >nul 2>&1
if errorlevel 1 (
  echo [AVISO] No se encontro "npm". El puente de WhatsApp NO se instalo.
  echo La app web igual funciona. Para WhatsApp/PDF instala Node.js LTS
  echo desde https://nodejs.org/ y luego, en whatsapp-bridge, ejecuta: npm install
) else (
  echo Esto descarga Chromium ^(~300 MB^), puede tardar varios minutos...
  cd whatsapp-bridge
  call npm install
  cd ..
)

echo.
echo ============================================
echo   Listo.
echo   1^) Edita .env y pon tu DEEPSEEK_API_KEY
echo   2^) Ejecuta Iniciar.cmd
echo ============================================
pause
endlocal
