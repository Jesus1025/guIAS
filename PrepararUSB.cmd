@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo === Preparando copia LIMPIA para USB ===
echo.

:: Carpeta destino: hermana de esta, con sufijo -USB
set "DEST=%~dp0..\guias-profes-USB"

echo Origen : %~dp0
echo Destino: %DEST%
echo.
echo Se EXCLUYEN (se vuelven a crear en el PC nuevo con Instalar.cmd):
echo   .venv, node_modules, __pycache__, .wwebjs_auth, .wwebjs_cache, media, logs
echo   y los archivos .env, *.db, *.log
echo.

robocopy "%~dp0." "%DEST%" /E /XD ".venv" "node_modules" "__pycache__" ".wwebjs_auth" ".wwebjs_cache" "media" "logs" ".git" /XF ".env" "*.db" "*.log" /NFL /NDL /NJH /NP

echo.
echo === Listo ===
echo 1) Copia la carpeta "%DEST%" a tu USB.
echo 2) En el PC nuevo: pega la carpeta y lee INSTALACION.md (o ejecuta Instalar.cmd).
echo.
pause
endlocal
