# 📚 Guías Profes

Software para que profesores creen **guías, evaluaciones y planificaciones NEEP**
(necesidades educativas especiales) **listas para imprimir**, solo hablándole por
**WhatsApp** o desde un panel web. Es la evolución de `kit_neep`: en vez de generar
las guías a mano en la terminal, un agente sobre **DeepSeek** las arma, les pone los
**pictogramas ARASAAC**, genera el **PDF** y se lo manda al profe.

## Cómo funciona

```
WhatsApp ─► puente Node ─► webhook ─► agente DeepSeek (entiende qué quiere)
                                            │
   DeepSeek(contenido JSON) ─► Pydantic ─► Jinja2(HTML gamma) ─► ARASAAC/Pollinations
                                            │
              validar ─► HTML ─► puente(HTML→PDF) ─► PDF + HTML al profe
```

- **El LLM nunca escribe HTML**: produce solo el contenido (JSON validado con
  Pydantic) y las plantillas Jinja2 lo convierten en el HTML imprimible exacto del
  estándar NEEP. Así el formato sale perfecto siempre.
- **Imágenes**: ARASAAC oficial primero; si falta, Pollinations (IA). Se incrustan en
  base64 → el PDF/HTML se imprimen sin internet.
- **PDF**: lo genera el puente Node con el Chromium de puppeteer (idéntico a imprimir
  desde Chrome).
- **Multi-colegio**: cada colegio tiene su configuración (alumnado, logo, estándar).

## Requisitos
- Python 3.10+ y Node.js 18+ (el puente usa `fetch` nativo).
- Una API key de DeepSeek.

## Instalación

> 🧭 **¿PC nuevo / traslado por USB?** Sigue **[INSTALACION.md](INSTALACION.md)**: guía
> paso a paso (instalar Python/Node + toda la paquetería), pensada para seguirla a mano
> o con Cline. En Windows basta con `Instalar.cmd`. Para armar el USB usa `PrepararUSB.cmd`.

```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt      # Windows
# .venv/bin/pip install -r requirements.txt        # Linux/Mac
copy .env.example .env                              # y completa DEEPSEEK_API_KEY, etc.
.venv\Scripts\python -m scripts.seed               # crea colegio + profesor demo

cd whatsapp-bridge && npm install && cd ..
```

## Correr
```bash
# App web + API (puerto 8190)
.venv\Scripts\python run.py
# En otra terminal: puente WhatsApp (puerto 8191) — escanea el QR
cd whatsapp-bridge && node index.js
```
O todo junto con PM2: `pm2 start ecosystem.config.js`.

Puertos: **8190** (app) y **8191** (puente). Se eligieron libres para no chocar con
otras apps del equipo (8088/8090/8091/8099 ya están ocupados).

## Uso
1. Entra al panel (`http://localhost:8190`) con Google; el super admin aprueba al
   profe y lo asigna a un colegio en `/admin`.
2. El profe crea material desde el panel **o** por WhatsApp:
   - *“hazme una guía de la fotosíntesis para sexto”*
   - *“una evaluación de los microorganismos para quinto, 30 puntos”*
3. Recibe el **PDF** (imprimir) y el **HTML** (editar imágenes/textos en el navegador).

## Estructura
```
app/
  estandar_neep.py   ← el estándar NEEP como prompt (de CLAUDE.md de kit_neep)
  esquemas.py        ← contrato Pydantic del contenido
  render.py          ← Jinja2 → HTML gamma
  services/
    deepseek.py      ← cliente de la API
    ia.py            ← agente conversacional (WhatsApp/web)
    generador.py     ← orquesta: contenido → render → imágenes → PDF
    imagenes.py      ← ARASAAC + Pollinations
    validador.py     ← chequeos pedagógicos (puntajes, pictogramas)
    whatsapp.py      ← cliente del puente
  routers/           ← webhook, login Google, panel, admin
templates/
  gamma/             ← plantillas del HTML imprimible (base, documento, planificación)
  *.html             ← páginas del panel web
whatsapp-bridge/     ← puente Node (whatsapp-web.js + puppeteer)
```

## Créditos de imágenes
Pictogramas de **ARASAAC** (https://arasaac.org), gratuitos con licencia CC.
Respaldo con **Pollinations.ai**.
