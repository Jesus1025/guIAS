"""Agente conversacional sobre DeepSeek (function calling).

Es el que habla con el profesor por WhatsApp (y por el chat web). Entiende qué
quiere (guía / evaluación / planificación, tema, curso), repregunta si falta algo
y, cuando tiene lo necesario, llama la herramienta `generar_documento`, que dispara
el motor pesado (generador.py). Devuelve la respuesta y los documentos generados
para que el canal los envíe.
"""
from __future__ import annotations

import datetime as _dt
import json
import time

from sqlalchemy.orm import Session

from ..logger import get_logger
from ..models import GeneratedDoc, School, User
from . import generador, whatsapp
from .deepseek import IAError, chat

log = get_logger("ia")

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MAX_RONDAS = 6

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "generar_documento",
            "description": ("Crea un documento NEEP imprimible (guía, evaluación o "
                            "planificación) y se lo envía al profesor. Llama esta "
                            "herramienta SOLO cuando tengas claro el tipo, el tema y el "
                            "curso. Si falta algo, pregúntalo antes en vez de llamar."),
            "parameters": {
                "type": "object",
                "properties": {
                    "tipo": {"type": "string", "enum": ["guia", "evaluacion", "planificacion"],
                             "description": "guia, evaluacion o planificacion"},
                    "tema": {"type": "string", "description": "Tema/contenido (ej: 'la fotosíntesis')"},
                    "curso": {"type": "string", "description": "Curso/nivel (ej: 'Sexto Básico')"},
                    "asignatura": {"type": "string", "description": "Asignatura, si se sabe"},
                    "puntaje": {"type": "integer", "description": "Puntaje total (solo evaluaciones)"},
                    "notas": {"type": "string", "description": "Indicaciones extra del profesor (enfoque, cantidad de actividades, etc.)"},
                },
                "required": ["tipo", "tema", "curso"],
            },
        },
    },
]


def _contexto_profesor(user: User) -> str:
    """Lo que sabemos del profe (asignatura/curso habitual), para no preguntar de más."""
    datos = []
    if (user.subject or "").strip():
        datos.append(f"enseña {user.subject.strip()}")
    if (user.grade or "").strip():
        datos.append(f"habitualmente en {user.grade.strip()}")
    if not datos:
        return ""
    return (f"\n{(user.name or 'El profe').split(' ')[0]} {' '.join(datos)}: úsalo como "
            "valor por defecto si no menciona asignatura o curso (pero confírmalo si hay dudas).")


def _system_prompt(school: School, user: User, today: _dt.date) -> str:
    nombre_bot = (school.assistant_name or "").strip() or "Profe IA"
    primer = (user.name or "profe").split(" ")[0]
    return f"""Eres "{nombre_bot}", el asistente del colegio {school.name} que crea
material educativo NEEP (necesidades educativas especiales) listo para imprimir.
Hablas español chileno, cercano y breve. Estás hablando con {primer}.{_contexto_profesor(user)}

HOY es {DIAS[today.weekday()]} {today.isoformat()}.

PUEDES crear: GUÍAS de aprendizaje, EVALUACIONES (con puntaje) y PLANIFICACIONES.
Para crear algo necesitas: el TIPO, el TEMA y el CURSO. Si el profe no lo dijo,
pregúntalo en UNA línea corta. Para evaluaciones, si no dice el puntaje, asume 30.

Cuando tengas tipo + tema + curso, llama la herramienta generar_documento. Tras
llamarla, el documento se envía automáticamente; tú solo confirma en una línea
con un emoji (ej: "✅ Lista tu guía de la fotosíntesis, te la mando 📄").

REGLAS:
- NUNCA digas que creaste o enviaste algo si no llamaste la herramienta en este turno.
- No muestres el contenido de la guía en el chat: solo se entrega como archivo.
- Formato WhatsApp: texto plano, *negritas* con un asterisco. Nada de markdown.
- Si te preguntan otra cosa, responde simpático y breve y vuelve al tema."""


async def _ejecutar_tool(db: Session, school: School, user: User, name: str,
                         args: dict, canal: str) -> tuple[dict, GeneratedDoc | None]:
    if name != "generar_documento":
        return {"ok": False, "error": f"herramienta desconocida: {name}"}, None

    tipo = args.get("tipo")
    if tipo not in ("guia", "evaluacion", "planificacion"):
        return {"ok": False, "error": "tipo inválido"}, None
    tema = (args.get("tema") or "").strip()
    curso = (args.get("curso") or "").strip()
    if not tema or not curso:
        return {"ok": False, "error": "faltan tema o curso"}, None

    partes = [f"Crea una {tipo} sobre '{tema}' para {curso}."]
    if args.get("asignatura"):
        partes.append(f"Asignatura: {args['asignatura']}.")
    if tipo == "evaluacion":
        partes.append(f"Puntaje total: {int(args.get('puntaje') or 30)} puntos.")
    if args.get("notas"):
        partes.append(f"Indicaciones: {args['notas']}.")
    peticion = " ".join(partes)

    # Aviso proactivo: generar tarda (IA + imágenes + PDF). Avisamos antes de empezar.
    if canal == "whatsapp" and user.phone:
        nombre = {"guia": "guía", "evaluacion": "evaluación"}.get(tipo, "planificación")
        await whatsapp.enviar_texto(user.phone, f"📝 Estoy armando tu {nombre} sobre "
                                    f"{tema}. Dame unos segundos…")
    try:
        gd = await generador.generar(db, school, user, tipo, peticion)
    except IAError as e:
        return {"ok": False, "error": str(e)}, None
    return {"ok": True, "id": gd.id, "titulo": gd.title, "tipo": tipo,
            "pdf_listo": bool(gd.pdf_path)}, gd


async def conversar(db: Session, school: School, user: User, mensajes: list[dict],
                    today: _dt.date | None = None, canal: str = "whatsapp") -> dict:
    """Loop del agente. Devuelve {'reply': str, 'docs': [GeneratedDoc]}."""
    today = today or _dt.date.today()
    msgs: list[dict] = [{"role": "system", "content": _system_prompt(school, user, today)}]
    msgs += [{"role": m["role"], "content": m["content"]}
             for m in mensajes[-12:] if m.get("content") and m.get("role") in ("user", "assistant")]

    docs: list[GeneratedDoc] = []
    for _ in range(MAX_RONDAS):
        try:
            msg = await chat(msgs, tools=TOOLS, temperature=0.3, max_tokens=900)
        except IAError:
            if docs:
                return {"reply": "✅ Tu documento quedó listo, te lo mando.", "docs": docs}
            raise
        tool_calls = msg.get("tool_calls")
        if not tool_calls:
            reply = (msg.get("content") or "").strip() or "🤔 ¿Me lo dices de otra forma?"
            return {"reply": reply.replace("**", "*"), "docs": docs}

        msgs.append(msg)
        for tc in tool_calls:
            fn = tc.get("function") or {}
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            resultado, gd = await _ejecutar_tool(db, school, user, fn.get("name", ""), args, canal)
            if gd:
                docs.append(gd)
            log.info("tool %s(%s) -> ok=%s", fn.get("name"), args, resultado.get("ok"))
            msgs.append({"role": "tool", "tool_call_id": tc.get("id"),
                         "content": json.dumps(resultado, ensure_ascii=False, default=str)})

    return {"reply": "Generé lo que pude; revisa el panel para confirmar.", "docs": docs}


# ---------------------------------------------------------------------------
# Memoria conversacional por teléfono (en memoria del proceso)
# ---------------------------------------------------------------------------
_MEMORIA: dict[str, dict] = {}
MEMORIA_TTL = 30 * 60
MEMORIA_MAX = 12


def memoria_de(clave: str) -> list[dict]:
    item = _MEMORIA.get(clave)
    if not item or time.time() - item["ts"] > MEMORIA_TTL:
        return []
    return list(item["msgs"])


def recordar(clave: str, role: str, content: str) -> None:
    item = _MEMORIA.setdefault(clave, {"ts": time.time(), "msgs": []})
    item["ts"] = time.time()
    item["msgs"].append({"role": role, "content": content[:2000]})
    item["msgs"] = item["msgs"][-MEMORIA_MAX:]
