# 🧭 Guía de instalación — Guías Profes

Esta guía deja el proyecto andando en un PC nuevo (Windows) desde cero. Está escrita
para que **Cline (con la API de DeepSeek) la siga paso a paso** y también para leerla a mano.

> **Para Cline / asistente IA:** Abre esta carpeta en VS Code y di:
> *"Lee `INSTALACION.md` y ayúdame a instalar el proyecto paso a paso: ejecuta cada
> comando en la terminal, revisa la salida y, si algo falla, resuélvelo con la sección
> *Problemas comunes* antes de continuar."*
> Ejecuta los comandos en la terminal integrada (PowerShell). **No** hace falta
> `activate` el entorno: siempre se llama a `.venv\Scripts\python.exe` directamente
> (así no estorba la *Execution Policy* de PowerShell).

---

## 0. Resumen en 1 minuto

1. Instalar **Python 3.12** y **Node.js LTS** (una vez por PC).
2. Copiar esta carpeta desde el USB (sin `.venv` ni `node_modules`).
3. Doble clic en **`Instalar.cmd`** (crea el entorno, instala todo, crea la BD demo).
4. Pegar tu **`DEEPSEEK_API_KEY`** en el archivo **`.env`**.
5. Doble clic en **`Iniciar.cmd`** → se abre `http://localhost:8190` y el QR de WhatsApp.

Si algo del paso 3 falla, sigue la **instalación manual** (sección 4).

---

## 1. Requisitos previos (instalar una sola vez)

### Python 3.12 (obligatorio)
- Recomendado: **3.12** (también sirve 3.11 o 3.13; mínimo 3.10).
- Opción rápida (terminal con permisos):
  ```powershell
  winget install -e --id Python.Python.3.12
  ```
- Opción manual: descarga desde https://www.python.org/downloads/ y, en el instalador,
  **marca la casilla “Add python.exe to PATH”**.
- Verifica (abre una terminal NUEVA):
  ```powershell
  python --version
  ```
  Debe decir `Python 3.1x.x`. Si dice "no se reconoce", cierra y abre la terminal, o
  reinstala marcando *Add to PATH*.

### Node.js 18+ (necesario para WhatsApp y para el PDF en el servidor)
- Opción rápida:
  ```powershell
  winget install -e --id OpenJS.NodeJS.LTS
  ```
- Opción manual: https://nodejs.org/ (versión **LTS**).
- Verifica:
  ```powershell
  node --version
  npm --version
  ```
> El panel web y la generación de HTML funcionan **sin** Node. Node solo se necesita
> para (a) enviar/recibir por WhatsApp y (b) generar el PDF en el servidor. Aun sin
> Node, cada HTML trae un botón **🖨 PDF** que imprime desde el navegador.

---

## 2. Copiar el proyecto desde el USB

Copia la carpeta `guias-profes` del USB a un lugar cómodo, por ejemplo el Escritorio.

**Importante:** NO se copian `.venv` ni `whatsapp-bridge/node_modules` (son específicos
de cada PC y se vuelven a crear aquí). Si usaste `PrepararUSB.cmd` para armar el USB, ya
vienen excluidos.

---

## 3. Instalación automática (camino fácil)

Doble clic en **`Instalar.cmd`** (o en la terminal, dentro de la carpeta):
```powershell
.\Instalar.cmd
```
Hace todo: crea el entorno virtual, instala la paquetería de Python, copia `.env`,
crea la base de datos con un colegio y profesor de demo, e instala el puente Node.

Cuando termine, salta al **paso 5 (configurar `.env`)**.

---

## 4. Instalación manual (si `Instalar.cmd` falla)

Ejecuta esto en la terminal, **dentro de la carpeta del proyecto**, en orden:

```powershell
:: 1) Crear el entorno virtual de Python
python -m venv .venv

:: 2) Actualizar pip e instalar la paquetería de Python
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\pip install -r requirements.txt

:: 3) Crear el archivo de configuración (si no existe)
copy .env.example .env

:: 4) Crear la base de datos + datos demo
.venv\Scripts\python -m scripts.seed

:: 5) (Opcional) Verificar que todo el motor funciona, sin usar la API
.venv\Scripts\python -m scripts._smoke_check

:: 6) Instalar el puente WhatsApp (descarga Chromium, ~300 MB, tarda)
cd whatsapp-bridge
npm install
cd ..
```

**Paquetería que se instala:**
- *Python* (de `requirements.txt`): fastapi, uvicorn, sqlalchemy, jinja2,
  python-multipart, httpx, python-dotenv, pydantic, itsdangerous, authlib, Pillow.
- *Node* (de `whatsapp-bridge/package.json`): express, qrcode-terminal,
  whatsapp-web.js (este último arrastra puppeteer + Chromium).

---

## 5. Configurar `.env` (¡este paso es clave!)

Abre el archivo **`.env`** y completa:

| Variable | ¿Para qué? | ¿Obligatoria? |
|---|---|---|
| `DEEPSEEK_API_KEY` | El "cerebro" que genera el contenido. **Sin ella no se genera nada.** | **Sí** |
| `SECRET_KEY` | Firma de sesiones. Pon una frase larga cualquiera. | Recomendada |
| `WHATSAPP_BRIDGE_TOKEN` | Clave compartida app↔puente. Déjala igual en `.env` y en `ecosystem.config.js`. | Si usas WhatsApp |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | Login con Google. Vacío = modo local abierto (sin login). | No |
| `ADMIN_PASSWORD` / `SUPER_ADMIN_EMAIL` | Acceso al panel `/admin`. | No |

> Tu `DEEPSEEK_API_KEY` se saca de https://platform.deepseek.com/ → API Keys.
> Es **la misma key** que puedes usar en Cline.

---

## 6. Arrancar

### Opción A — todo de una vez
Doble clic en **`Iniciar.cmd`**: abre la app (puerto **8190**) y el puente WhatsApp
(puerto **8191**), y abre el navegador. En la ventana "Guias WhatsApp" aparece un **QR**:
escanéalo desde WhatsApp → *Dispositivos vinculados*.

### Opción B — manual, en dos terminales
```powershell
:: Terminal 1 — app web + API
.venv\Scripts\python run.py

:: Terminal 2 — puente WhatsApp (escanea el QR)
cd whatsapp-bridge
node index.js
```

Luego entra a **http://localhost:8190**.
- Sin Google configurado, entras directo en "modo local".
- El super admin crea el colegio y aprueba profesores en **/admin**.

---

## 7. Verificar que quedó listo

```powershell
.venv\Scripts\python -m scripts._smoke_check
```
Debe terminar con **`=== TODO OK ===`**. Eso confirma que imports, prompts y el
render de guías/evaluaciones/planificaciones funcionan (no usa la API de DeepSeek).

Para probar la generación real, entra al panel y crea una guía, o escríbele por
WhatsApp: *"hazme una guía de la fotosíntesis para sexto"*.

---

## 8. Problemas comunes

| Síntoma | Causa / Solución |
|---|---|
| `python` no se reconoce | Cierra y abre la terminal. Si sigue, reinstala Python marcando **Add to PATH**. |
| `npm` / `node` no se reconoce | Instala Node.js LTS (sección 1) y abre terminal nueva. |
| Error al crear `.venv` | Asegúrate de estar en la carpeta del proyecto y de tener Python 3.10+. |
| `pip install` falla al compilar | Usa Python 3.12 (tiene "wheels" para todo). Evita versiones muy nuevas/raras. |
| PowerShell bloquea scripts (`.ps1`) | No aplica: siempre llamamos `.venv\Scripts\python.exe` directo, sin `activate`. |
| `npm install` tarda muchísimo | Normal: descarga Chromium (~300 MB). Necesita internet. Déjalo terminar. |
| Puerto 8190 u 8191 ocupado | Cambia `APP_PORT` en `.env` y `BRIDGE_PORT` en `ecosystem.config.js`. |
| El QR no aparece | Mira la ventana/terminal "Guias WhatsApp". Borra `whatsapp-bridge\.wwebjs_auth` y reinicia para re-vincular. |
| "El asistente no está configurado" | Falta `DEEPSEEK_API_KEY` en `.env`. Complétala y reinicia la app. |
| El PDF no se genera solo | Necesita el puente Node corriendo. Mientras tanto usa el botón 🖨 PDF del HTML. |

---

## 9. Estructura (referencia rápida)

```
guias-profes/
  Instalar.cmd      ← instala todo (Python + Node + BD demo)
  Iniciar.cmd       ← arranca app + puente
  Detener.cmd       ← cierra ambos
  PrepararUSB.cmd   ← arma una copia LIMPIA para llevar en USB
  run.py            ← arranca el servidor web (FastAPI)
  requirements.txt  ← paquetería Python
  .env              ← tu configuración (DEEPSEEK_API_KEY, etc.)
  app/              ← código de la app (agente, generador, plantillas, rutas)
  templates/        ← HTML del panel y de las guías imprimibles
  whatsapp-bridge/  ← puente Node (WhatsApp + PDF con Chromium)
  scripts/          ← seed (datos demo) y _smoke_check (verificación)
```

Para entender qué hace cada cosa, lee también `README.md`.
