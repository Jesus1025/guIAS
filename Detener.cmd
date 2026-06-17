@echo off
chcp 65001 >nul
echo Deteniendo procesos de Guias Profes...
taskkill /fi "WINDOWTITLE eq Guias App*" /t /f >nul 2>&1
taskkill /fi "WINDOWTITLE eq Guias WhatsApp*" /t /f >nul 2>&1
echo Listo.
