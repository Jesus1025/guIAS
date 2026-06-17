@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Iniciando app (puerto 8190) y puente WhatsApp (puerto 8191)...
start "Guias App" .venv\Scripts\python run.py
start "Guias WhatsApp" cmd /c "cd whatsapp-bridge && node index.js"
timeout /t 3 >nul
start http://localhost:8190
echo Listo. Escanea el QR en la ventana "Guias WhatsApp".
