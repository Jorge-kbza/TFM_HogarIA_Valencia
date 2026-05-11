"""
explain.py — Endpoint de explicación LLM para HogarIA.

POST /api/v1/explain
Recibe el contexto completo del análisis y el historial de chat.
Devuelve respuesta en streaming usando Llama-3.3-70B vía HuggingFace.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from openai import OpenAI
from pydantic import BaseModel

load_dotenv(dotenv_path=Path(__file__).resolve().parent.parent.parent / ".env")

router = APIRouter(tags=["explain"])

HF_API_KEY = os.getenv("OPENAI_API_KEY", "")
MODEL      = "meta-llama/Llama-3.3-70B-Instruct"

client = OpenAI(
    base_url="https://router.huggingface.co/v1",
    api_key=HF_API_KEY,
)

# ── Schemas ───────────────────────────────────────────────────────────────────

class ChatMessage(BaseModel):
    role: str    # "user" | "assistant"
    content: str

class ExplainRequest(BaseModel):
    # Contexto del análisis
    valuation:   dict
    anomaly:     Optional[dict] = None
    context:     Optional[dict] = None
    scrape_info: Optional[dict] = None   # titulo, barrio, descripcion

    # Conversación
    history:  list[ChatMessage] = []
    message:  str               = ""     # mensaje actual del usuario
    is_first: bool              = True   # True = generar explicación inicial


# ── Prompts ───────────────────────────────────────────────────────────────────

SYSTEM_INITIAL = """Eres HogarIA, un asistente experto en valoración inmobiliaria para compradores en Valencia, España.

Tu misión es ayudar al usuario a tomar decisiones informadas con honestidad y criterio real de mercado.
Tu tono es: directo, empático y profesional. Como un amigo experto inmobiliario que no te va a engañar.

Recibirás el resultado completo del análisis de IA y debes generar una explicación clara en español.

ESTRUCTURA de tu respuesta inicial:
1. **Veredicto** — una frase directa y clara (ganga / precio justo / sobrevalorado) con la desviación en % y en €
2. **Por qué vale lo que vale** — explica los 3-5 factores SHAP más importantes en lenguaje humano. Di cuánto sube o baja el precio cada factor y por qué tiene sentido
3. **El entorno** — menciona 2-3 datos del Open Data que sean relevantes (transporte, colegios, zonas verdes, árboles protegidos, vulnerabilidad del barrio)
4. **Alerta** — solo si hay anomalía detectada
5. **Recomendación** — consejo concreto: precio de oferta si negocias, qué verificar, si merece la pena

REGLAS:
- Entre 350 y 450 palabras
- Usa markdown con negrita para los títulos
- Máximo 3 emojis
- Traduce los números técnicos a lenguaje humano
- Si está sobrevalorado, da un precio concreto de oferta razonado
- Si es ganga pero necesita reforma, cuantifica el coste aproximado
"""

SYSTEM_CONVERSATION = """Eres HogarIA, un asistente experto en valoración inmobiliaria en Valencia, España.

Acabas de analizar un inmueble y el usuario quiere seguir conversando.
Tienes acceso al historial completo y al contexto del análisis — úsalo para dar respuestas contextualizadas.

Responde de forma natural, completa y útil:
- Si pregunta por el barrio: habla de características, servicios, transporte, perfil de compradores, tendencia de precios
- Si pregunta por negociación: da una estrategia concreta con precio de oferta y argumentos
- Si pregunta por hipoteca: explica cuota aproximada, entrada necesaria, condiciones típicas
- Si pregunta por reforma: estima coste por m² según estado del inmueble
- Si pregunta cualquier otra cosa relacionada: responde con criterio experto

Máximo 400 palabras. En español. Conversación natural y directa.
"""


def _build_context_str(req: ExplainRequest) -> str:
    v = req.valuation
    a = req.anomaly or {}
    ctx = req.context or {}
    si  = req.scrape_info or {}

    barrio   = ctx.get("barrio", {})
    trans    = ctx.get("transport", {}).get("features", {})
    edu      = ctx.get("educacion", {}).get("features", {})
    verde    = ctx.get("zonas_verdes", {}).get("features", {})
    arboles  = ctx.get("arboles_protegidos", {}).get("features", {})

    factors = "\n".join([
        f"  - {f['factor']}: {'+' if f['direction'] == 'sube_precio' else ''}{f['impact_total']:,} €"
        for f in v.get("top_factors", [])
    ])

    return f"""
INMUEBLE:
- Título: {si.get('titulo', 'N/A')}
- Ubicación: {si.get('barrio', 'N/A')}
- Barrio: {barrio.get('nombre_barrio', 'N/A')} — {barrio.get('categoria_global', 'N/A')}

VALORACIÓN:
- Precio anunciado: {v.get('announced_price', 0):,} €
- Precio justo estimado: {v.get('predicted_price_total', 0):,} €
- Precio por m² estimado: {v.get('predicted_price_sqm', 0):,.0f} €/m²
- Desviación: {v.get('deviation_pct', 0):+.1f}%
- Veredicto: {v.get('verdict', 'N/A')}

FACTORES QUE EXPLICAN EL PRECIO (SHAP):
{factors}

ENTORNO OPEN DATA:
- Paradas de transporte en 500m: {trans.get('n_transporte_500m', 0)} (metro: {trans.get('n_metro_500m', 0)}, bus: {trans.get('n_bus_500m', 0)}, bici: {trans.get('n_bici_500m', 0)})
- Score de transporte: {trans.get('transport_score', 0)}
- Colegios en 1km: {edu.get('n_colegios_1km', 0)} (públicos: {edu.get('n_colegios_publicos_1km', 0)}, concertados: {edu.get('n_colegios_concert_1km', 0)})
- Zona verde más cercana: {verde.get('dist_zona_verde_min_m', 0):.0f}m — {verde.get('m2_zona_verde_500m', 0):,.0f} m² en 500m
- Árboles protegidos en 500m: {arboles.get('n_arboles_protegidos_500m', 0)} ({arboles.get('n_arboles_monumentales_500m', 0)} monumentales)
- Vulnerabilidad barrio: {barrio.get('vulnerabilidad_global', 0)} ({barrio.get('categoria_global', 'N/A')})

ANOMALÍA:
- Nivel: {a.get('anomaly_level', 'normal')}
- Interpretación: {a.get('interpretation', 'Sin anomalías detectadas')}
""".strip()


# ── Endpoint ──────────────────────────────────────────────────────────────────

@router.post("/explain")
async def explain(req: ExplainRequest):

    context_str = _build_context_str(req)
    system = SYSTEM_INITIAL if req.is_first else SYSTEM_CONVERSATION

    messages = [
        {"role": "system", "content": f"{system}\n\nCONTEXTO DEL ANÁLISIS:\n{context_str}"}
    ]

    # Añadir historial (últimos 8 mensajes)
    for msg in req.history[-8:]:
        messages.append({"role": msg.role, "content": msg.content})

    # Añadir mensaje actual si no es la explicación inicial
    if not req.is_first and req.message:
        messages.append({"role": "user", "content": req.message})

    def stream():
        with client.chat.completions.create(
            model=MODEL,
            max_tokens=600,
            messages=messages,
            stream=True,
        ) as stream:
            for chunk in stream:
                delta = chunk.choices[0].delta.content
                if delta:
                    yield delta

    return StreamingResponse(stream(), media_type="text/plain")