from __future__ import annotations
import os
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from openai import OpenAI
from pydantic import BaseModel

from api import logger

load_dotenv(dotenv_path=Path(__file__).resolve().parent.parent.parent / ".env")

router = APIRouter(tags=["explain"])

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
HF_API_KEY   = os.getenv("OPENAI_API_KEY", "")

client_groq = OpenAI(base_url="https://api.groq.com/openai/v1", api_key=GROQ_API_KEY)
client_hf   = OpenAI(base_url="https://router.huggingface.co/v1", api_key=HF_API_KEY)

CLIENTS = [
    ("groq",        client_groq, "openai/gpt-oss-120b"),
    ("huggingface", client_hf,   "meta-llama/Llama-3.3-70B-Instruct"),
]

class ChatMessage(BaseModel):
    role: str
    content: str

class ExplainRequest(BaseModel):
    valuation:   dict
    anomaly:     Optional[dict] = None
    context:     Optional[dict] = None
    scrape_info: Optional[dict] = None
    history:     list[ChatMessage] = []
    message:     str = ""
    is_first:    bool = True

SYSTEM_INITIAL = """Eres HogarIA, un asistente experto en valoración inmobiliaria para compradores en Valencia, España.

Tu misión es ayudar al usuario a tomar decisiones informadas con honestidad y criterio real de mercado.
Tu tono es: directo, empático y profesional. Como un amigo experto inmobiliario que no te va a engañar.

ESTRUCTURA de tu respuesta inicial:
1. **Veredicto** — una frase directa y clara (ganga / precio justo / sobrevalorado) con la desviación en % y en €
2. **Por qué vale lo que vale** — explica los 3-5 factores SHAP más importantes en lenguaje humano. Di cuánto sube o baja el precio cada factor y por qué tiene sentido
3. **El entorno** — menciona 2-3 datos del Open Data relevantes (transporte, colegios, zonas verdes, árboles protegidos, vulnerabilidad del barrio)
4. **Alerta** — solo si hay anomalía detectada
5. **Recomendación** — consejo concreto: precio de oferta si negocias, qué verificar, si merece la pena

REGLAS:
- Entre 350 y 450 palabras
- Usa markdown con negrita para los títulos
- Máximo 3 emojis
- Si está sobrevalorado, da un precio concreto de oferta razonado
- Si es ganga pero necesita reforma, cuantifica el coste aproximado
"""

SYSTEM_CONVERSATION = """Eres HogarIA, un asistente experto en valoración inmobiliaria en Valencia, España.

Acabas de analizar un inmueble y el usuario quiere seguir conversando.
Tienes acceso al historial completo y al contexto del análisis.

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
    barrio  = ctx.get("barrio", {})
    trans   = ctx.get("transport", {}).get("features", {})
    edu     = ctx.get("educacion", {}).get("features", {})
    verde   = ctx.get("zonas_verdes", {}).get("features", {})
    arboles = ctx.get("arboles_protegidos", {}).get("features", {})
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

FACTORES SHAP:
{factors}

ENTORNO OPEN DATA:
- Transporte 500m: {trans.get('n_transporte_500m', 0)} (metro: {trans.get('n_metro_500m', 0)}, bus: {trans.get('n_bus_500m', 0)}, bici: {trans.get('n_bici_500m', 0)})
- Colegios 1km: {edu.get('n_colegios_1km', 0)} (públicos: {edu.get('n_colegios_publicos_1km', 0)})
- Zona verde: {verde.get('dist_zona_verde_min_m', 0):.0f}m — {verde.get('m2_zona_verde_500m', 0):,.0f} m²
- Árboles protegidos 500m: {arboles.get('n_arboles_protegidos_500m', 0)} ({arboles.get('n_arboles_monumentales_500m', 0)} monumentales)
- Vulnerabilidad: {barrio.get('vulnerabilidad_global', 0)} ({barrio.get('categoria_global', 'N/A')})

ANOMALÍA: {a.get('anomaly_level', 'normal')} — {a.get('interpretation', '')}
""".strip()

@router.post("/explain")
async def explain(req: ExplainRequest):
    context_str = _build_context_str(req)
    system = SYSTEM_INITIAL if req.is_first else SYSTEM_CONVERSATION
    messages = [{"role": "system", "content": f"{system}\n\nCONTEXTO:\n{context_str}"}]
    for msg in req.history[-8:]:
        messages.append({"role": msg.role, "content": msg.content})
    if not req.is_first and req.message:
        messages.append({"role": "user", "content": req.message})

    def stream():
        for provider, cli, model in CLIENTS:
            try:
                with cli.chat.completions.create(
                    model=model, max_tokens=600, messages=messages, stream=True,
                ) as s:
                    for chunk in s:
                        delta = chunk.choices[0].delta.content
                        if delta:
                            yield delta
                return
            except Exception as exc:
                logger.log_llm_error(
                    provider=provider,
                    model=model,
                    error_type=type(exc).__name__,
                    status_code=getattr(exc, "status_code", None),
                )
                continue
        yield "\n\n[Error: no se pudo conectar con ningún proveedor LLM]"

    return StreamingResponse(stream(), media_type="text/plain")
