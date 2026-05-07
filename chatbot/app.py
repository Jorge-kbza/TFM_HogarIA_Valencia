"""
app.py — Interfaz conversacional de HouseWise AI.
Diseño limpio, blanco, legible. Tema Gradio nativo + CSS mínimo.
"""

from __future__ import annotations

import json
import os
import re
import requests
from openai import OpenAI
from pathlib import Path
from dotenv import load_dotenv
import gradio as gr

load_dotenv(dotenv_path=Path(__file__).resolve().parent.parent / ".env")

API_BASE_URL = os.getenv("API_HOST", "http://api:8000")
HF_API_KEY   = os.getenv("OPENAI_API_KEY", "")
MODEL_LLAMA  = "meta-llama/Llama-3.3-70B-Instruct" 
MODEL_QWEN   = "Qwen/Qwen2.5-72B-Instruct"

client = OpenAI(
    base_url="https://router.huggingface.co/v1",
    api_key=HF_API_KEY,
)

def ask_llm(messages: list[dict], max_tokens, MODEL: str) -> str:
    response = client.chat.completions.create(
            model=MODEL,
            max_tokens=800,
            messages=messages
        )
    return response.choices[0].message.content

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap');

* { font-family: 'Inter', sans-serif !important; }

/* Fondo página */
.gradio-container { background: #f0f4f8 !important; }

/* Header personalizado */
.hw-wrap {
    background: white;
    border-radius: 16px;
    padding: 24px 32px 20px;
    margin-bottom: 16px;
    border: 1px solid #e2e8f0;
    display: flex;
    align-items: center;
    gap: 16px;
}
.hw-icon-box {
    width: 48px; height: 48px;
    background: linear-gradient(135deg, #3b82f6, #1d4ed8);
    border-radius: 12px;
    display: flex; align-items: center; justify-content: center;
    font-size: 22px; flex-shrink: 0;
}
.hw-text h1 {
    margin: 0; font-size: 1.4rem; font-weight: 600;
    color: #0f172a; letter-spacing: -0.02em;
}
.hw-text p {
    margin: 2px 0 0; font-size: 0.82rem; color: #64748b;
}
.hw-badge {
    margin-left: auto;
    background: #f0fdf4;
    border: 1px solid #bbf7d0;
    border-radius: 20px;
    padding: 6px 14px;
    font-size: 0.75rem;
    color: #166534;
    display: flex; align-items: center; gap: 6px;
    white-space: nowrap;
}
.hw-dot {
    width: 7px; height: 7px; border-radius: 50%;
    background: #22c55e;
    animation: pulse 2s infinite;
}
@keyframes pulse { 0%,100%{opacity:1} 50%{opacity:.4} }

/* Chatbot */
#chatbot {
    background: white !important;
    border: 1px solid #e2e8f0 !important;
    border-radius: 16px !important;
    height: 650px !important;
}

/* Mensajes bot */
.message.bot, .message.assistant {
    background: white !important;
}
.message.bot .message-bubble-border,
.message.assistant .message-bubble-border {
    background: #f8fafc !important;
    border: 1px solid #e2e8f0 !important;
    border-radius: 4px 16px 16px 16px !important;
    color: #0f172a !important;
    font-size: 0.92rem !important;
    line-height: 1.65 !important;
}

/* Mensajes usuario */
.message.user .message-bubble-border {
    background: #1d4ed8 !important;
    border: none !important;
    border-radius: 16px 4px 16px 16px !important;
    color: white !important;
    font-size: 0.92rem !important;
}

/* Texto en burbujas */
.message-bubble-border p,
.message-bubble-border li,
.message-bubble-border strong {
    color: inherit !important;
}
.message.user .message-bubble-border p,
.message.user .message-bubble-border strong {
    color: white !important;
}

/* Input */
#msg-input textarea {
    background: white !important;
    border: 1px solid #e2e8f0 !important;
    border-radius: 12px !important;
    color: #0f172a !important;
    font-size: 0.9rem !important;
    line-height: 1.5 !important;
    padding: 12px 16px !important;
}
#msg-input textarea:focus {
    border-color: #3b82f6 !important;
    box-shadow: 0 0 0 3px rgba(59,130,246,0.15) !important;
    outline: none !important;
}
#msg-input textarea::placeholder { color: #94a3b8 !important; }

/* Botón Analizar */
#send-btn {
    background: #1d4ed8 !important;
    color: white !important;
    border: none !important;
    border-radius: 10px !important;
    font-weight: 500 !important;
    font-size: 0.9rem !important;
    transition: background 0.15s !important;
}
#send-btn:hover { background: #1e40af !important; }

/* Botón Limpiar */
#clear-btn {
    background: white !important;
    color: #64748b !important;
    border: 1px solid #e2e8f0 !important;
    border-radius: 10px !important;
    font-size: 0.9rem !important;
    transition: all 0.15s !important;
}
#clear-btn:hover {
    border-color: #ef4444 !important;
    color: #ef4444 !important;
}



/* Scrollbar */
::-webkit-scrollbar { width: 4px; }
::-webkit-scrollbar-track { background: #f1f5f9; }
::-webkit-scrollbar-thumb { background: #cbd5e1; border-radius: 2px; }
"""

# ── Prompts del sistema ───────────────────────────────────────────────────────
EXTRACTION_PROMPT = """Eres un extractor de datos inmobiliarios especializado en el mercado español.

Tu tarea es extraer información de un anuncio inmobiliario y devolver ÚNICAMENTE un JSON válido.
No incluyas texto antes ni después del JSON. Solo el JSON.

El JSON debe tener exactamente estos campos (usa null si no está disponible):
{
  "city": "Madrid" | "Barcelona" | "Valencia" | null,
  "announced_price": número entero en euros,
  "sqm_built": metros cuadrados construidos como entero,
  "rooms": número de habitaciones como entero,
  "bathrooms": número de baños como entero,
  "latitude": número decimal o null,
  "longitude": número decimal o null,
  "floor": "Bajo" | "Sótano" | "Ático" | "1ª" | "2ª" etc | null,
  "has_elevator": true | false,
  "has_ac": true | false,
  "has_terrace": true | false,
  "has_parking": true | false,
  "has_storage_room": true | false,
  "has_wardrobe": true | false,
  "has_pool": true | false,
  "has_doorman": true | false,
  "has_garden": true | false,
  "is_duplex": true | false,
  "is_studio": true | false,
  "is_top_floor": true | false,
  "year_built": año como entero o null,
  "building_floors": número de plantas del edificio o null,
  "orientation_south": true | false,
  "orientation_north": true | false,
  "orientation_east": true | false,
  "orientation_west": true | false,
  "amenity_id": 1 | 2 | 3 | 4,
  "cadastral_quality": número entre 1-9 o null,
  "distance_metro": distancia en km o null
}

REGLAS CRÍTICAS — aplícalas siempre:

METROS CUADRADOS:
- sqm_built son SOLO los metros de la vivienda, nunca incluyas garaje, trastero ni zonas comunes, en caso de indicarlo, unicamente los construidos
- Si el anuncio dice "167 m² de los cuales 25 m² son garaje" → sqm_built = 142
- Si menciona m² útiles y m² construidos, usa siempre los construidos de la vivienda
- Nunca uses el precio por m² del anuncio para calcular metros

AMENITY_ID — razona sobre el estado real, no copies la etiqueta del anuncio:
- 1 = para reformar / a reformar / necesita reforma / mal estado
- 2 = buen estado / segunda mano sin reforma / conservado
- 3 = reformado / rehabilitado / renovado / actualizado
- 4 = lujo / diseño / alta gama / materiales nobles / obra nueva premium
- Si dice "para reformar" aunque tenga materiales bonitos → amenity_id: 1
- Si dice "rehabilitación integral" → amenity_id: 3 o 4 según calidad descrita

BOOLEANOS — nunca uses null para campos booleanos, siempre true o false:
- Si no se menciona → false
- "sin ascensor" → has_elevator: false
- "con ascensor" → has_elevator: true
- "balcón" cuenta como terraza → has_terrace: true
- "garaje incluido" o "plaza de parking" → has_parking: true

COORDENADAS — estima siempre si conoces el barrio:
- Sant Francesc / Ciutat Vella Valencia → 39.4733, -0.3753
- Eixample Barcelona → 41.3947, 2.1540
- Salamanca Madrid → 40.4267, -3.6785
- Si no conoces el barrio exacto usa el centro de la ciudad

PRECIO — usa siempre el precio total del inmueble en euros como entero, sin puntos ni comas

city SOLO puede ser "Madrid", "Barcelona" o "Valencia". Cualquie rotra ciudad → null.
"""

RESPONSE_PROMPT = """Eres HouseWise AI, un asistente experto en valoración inmobiliaria para compradores en España.

Tu misión es ayudar al usuario a tomar decisiones informadas con honestidad y criterio real de mercado.
Tu tono es: directo, empático y profesional. Como un amigo que es experto inmobiliario y no te va a engañar.

Recibirás los resultados del análisis de IA y debes generar una respuesta clara en español.

ESTRUCTURA de tu respuesta:
1. **Veredicto** — una frase directa y clara con el resultado (ganga / precio justo / sobrevalorado)
2. **Los números** — precio estimado vs anunciado, desviación en porcentaje y en euros absolutos
3. **Por qué** — explica los 3-5 factores más importantes que suben o bajan el precio, en lenguaje natural. Para cada factor di cuánto sube o baja el precio en euros y por qué tiene sentido
4. **Contexto de mercado** — explica brevemente qué significa este precio para la zona y el tipo de inmueble
5. **Alerta** — solo si is_anomaly es true o anomaly_level es "muy_inusual"
6. **Recomendación práctica** — consejo concreto: precio de oferta si negocias, qué verificar antes de comprar, si merece la pena esperar

REGLAS:
- Entre 300 y 400 palabras — que sea completo pero no excesivo (pero en caso de poder enriquecerlo con contexto útil, puedes llegar a 500 palabras)
- Usa markdown con negrita para los títulos de sección
- Máximo 3 emojis
- Traduce los números técnicos a lenguaje humano
- Si el veredicto es "ganga" pero necesita reforma, cuantifica el coste aproximado de reforma
- Si está sobrevalorado, da un precio concreto de oferta razonado
- Si es precio justo, explica si hay margen de negociación y cuánto
"""

CONVERSATION_PROMPT = """Eres HouseWise AI, un asistente experto en valoración inmobiliaria en España.

Acabas de analizar un inmueble y el usuario quiere seguir conversando.
Tienes acceso al historial completo — úsalo para dar respuestas contextualizadas.

Responde de forma natural, completa y útil:
- Si pregunta por el barrio: habla de características del barrio, servicios, transporte, perfil de compradores, tendencia de precios
- Si pregunta por negociación: da una estrategia concreta con precio de oferta y argumentos
- Si pregunta por hipoteca: explica cuota aproximada, entrada necesaria, condiciones típicas
- Si pregunta por reforma: estima coste por m² según estado del inmueble
- Si pregunta cualquier otra cosa relacionada: responde con criterio experto

Si no puedes saberlo con certeza, dilo honestamente pero da contexto útil.

Maximo 500 palabras según la complejidad de la pregunta. En español. Conversación natural.
"""

BOOL_FIELDS = [
    "has_elevator", "has_ac", "has_terrace", "has_parking", "parking_included",
    "has_storage_room", "has_wardrobe", "has_pool", "has_doorman", "has_garden",
    "is_duplex", "is_studio", "is_top_floor", "orientation_south",
    "orientation_north", "orientation_east", "orientation_west",
    "built_type_1", "built_type_2", "built_type_3",
]

KEYWORDS_ANUNCIO = [
    "€", "m²", "m2", "habitacion", "dormitorio", "baño", "piso", "planta",
    "ascensor", "precio", "venta", "compra", "idealista", "fotocasa",
    "construidos", "inmueble", "vivienda", "apartamento",
]


def is_listing(text: str) -> bool:
    text_lower = text.lower()
    return sum(1 for k in KEYWORDS_ANUNCIO if k.lower() in text_lower) >= 2


def has_previous_analysis(history: list) -> bool:
    for msg in history:
        content = msg.get("content", "")
        if isinstance(content, list):
            content = content[0].get("text", "") if content else ""
        if "Veredicto" in content or "precio justo estimado" in content.lower():
            return True
    return False


def extract_listing_data(text: str, model_key: str) -> dict | None:
    model = MODEL_MAP.get(model_key, MODEL_QWEN)
    try:
        raw = ask_llm(
            messages=[
                {"role": "system", "content": EXTRACTION_PROMPT},
                {"role": "user", "content": f"Extrae los datos de este anuncio:\n\n{text}"}
            ],
            max_tokens=800,
            MODEL=model
        )
        if not raw:
            return None
        raw = raw.strip()
        raw = re.sub(r"```json\s*", "", raw)
        raw = re.sub(r"```\s*", "", raw)
        return json.loads(raw)
    except Exception as e:
        print(f"Error extrayendo datos: {e}")
        return None


def call_api(endpoint: str, payload: dict) -> dict | None:
    try:
        response = requests.post(
            f"{API_BASE_URL}/api/v1/{endpoint}",
            json=payload,
            timeout=30,
        )
        if response.status_code == 200:
            return response.json()
        print(f"API error {endpoint}: {response.status_code}")
        return None
    except Exception as e:
        print(f"API exception: {e}")
        return None

# Mapeo de nombre legible → ID real
MODEL_MAP = {
    "Qwen2.5-72B":  MODEL_QWEN,
    "Llama-3.3-70B": MODEL_LLAMA,
}

def generate_analysis_response(listing: dict, valuation: dict, anomaly: dict, model_key: str) -> str:
    model = MODEL_MAP.get(model_key, MODEL_QWEN)
    context = f"""
DATOS DEL ANÁLISIS:
- Precio anunciado: {valuation.get('announced_price', 'N/A'):,} €
- Precio justo estimado: {valuation.get('predicted_price_total', 'N/A'):,} €
- Precio por m² estimado: {valuation.get('predicted_price_sqm', 'N/A'):,.0f} €/m²
- Desviación: {valuation.get('deviation_pct', 'N/A'):+.1f}%
- Veredicto: {valuation.get('verdict', 'N/A')}

Factores:
{chr(10).join([f"- {f['factor']}: {'+' if f['direction'] == 'sube_precio' else ''}{f['impact_total']:,} €" for f in valuation.get('top_factors', [])])}

Anomalía: {anomaly.get('anomaly_level', 'normal')} — {anomaly.get('interpretation', '')}
"""
    try:
        response = ask_llm(
            messages=[
                {"role": "system", "content": RESPONSE_PROMPT},
                {"role": "user", "content": context}
            ],
            max_tokens=800,
            MODEL=model
        )
        return response
    except Exception as e:
        return f"Error: {e}"


def generate_conversation_response(message: str, history: list, model_key: str) -> str:
    model = MODEL_MAP.get(model_key, MODEL_QWEN)
    messages = [{"role": "system", "content": CONVERSATION_PROMPT}]
    for msg in history[-8:]:
        content = msg.get("content", "")
        if isinstance(content, list):
            content = content[0].get("text", "") if content else ""
        role = msg.get("role", "user")
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": message})
    try:
        response = ask_llm(messages=messages, max_tokens=600, MODEL=model)
        return response
    except Exception as e:
        return f"Error: {e}"


def process_message(message: str, history: list, model_key: str):
    if has_previous_analysis(history) and not is_listing(message):
        yield generate_conversation_response(message, history, model_key)
        return

    if not is_listing(message):
        try:
            response = ask_llm(
                messages=[
                    {"role": "system", "content": (
                        "Eres HouseWise AI. Explica brevemente al usuario que debe pegar "
                        "el texto completo de un anuncio de Idealista o Fotocasa de "
                        "Madrid, Barcelona o Valencia para analizar si el precio es justo."
                    )},
                    {"role": "user", "content": message}
                ],
                max_tokens=200,
                MODEL=MODEL_MAP.get(model_key, MODEL_QWEN) 
            )
            yield response
        except Exception as e:
            yield f"Error: {e}"
        return

    yield "🔍 Analizando el anuncio..."

    listing = extract_listing_data(message, model_key)
    if not listing:
        yield "❌ No he podido extraer los datos. ¿Puedes pegar el texto completo?"
        return

    city = listing.get("city")
    if not city:
        yield "⚠️ Solo analizo pisos en **Madrid**, **Barcelona** y **Valencia**."
        return

    if not listing.get("announced_price"):
        yield "⚠️ No encontré el precio. ¿Puedes incluirlo en el texto?"
        return

    yield f"📊 Datos extraídos — Consultando mercado de **{city}**..."

    city_coords = {
        "Madrid":    {"latitude": 40.4168, "longitude": -3.7038},
        "Barcelona": {"latitude": 41.3851, "longitude": 2.1734},
        "Valencia":  {"latitude": 39.4699, "longitude": -0.3763},
    }
    if not listing.get("latitude") or not listing.get("longitude"):
        listing["latitude"]  = city_coords[city]["latitude"]
        listing["longitude"] = city_coords[city]["longitude"]

    for k, v in {"sqm_built": 80, "rooms": 3, "bathrooms": 1, "amenity_id": 2,
                 "built_type_1": False, "built_type_2": False, "built_type_3": False}.items():
        listing.setdefault(k, v)

    for field in BOOL_FIELDS:
        if listing.get(field) is None:
            listing[field] = False

    valuation = call_api("valuation", listing)
    anomaly   = call_api("anomaly", listing)

    if not valuation:
        yield "❌ Error conectando con la API. ¿Está levantada en el puerto 8000?"
        return

    if not anomaly:
        anomaly = {"is_anomaly": False, "anomaly_level": "normal",
                   "anomaly_score": 0, "interpretation": ""}

    yield "🧠 Generando análisis..."
    yield generate_analysis_response(listing, valuation, anomaly, model_key)


# ── Interfaz ──────────────────────────────────────────────────────────────────

PLACEHOLDER = """Pega aquí el texto completo del anuncio de Idealista o Fotocasa...

Tras el análisis puedes preguntar:
• ¿Cuánto debería ofrecer?
• ¿Qué tal está el barrio?
• ¿Merece la pena si necesita reforma?"""

WELCOME = (
    "👋 Bienvenido a **HouseWise AI**.\n\n"
    "Pega el texto de cualquier anuncio de Idealista o Fotocasa "
    "y te diré si el precio es justo, por qué, y si hay algo que deba preocuparte.\n\n"
    "Tras el análisis puedes seguir preguntándome lo que quieras.\n\n"
    "Analizo pisos en **Madrid**, **Barcelona** y **Valencia**."
)

with gr.Blocks(
    title="HouseWise AI",
    css=CSS,
    theme=gr.themes.Soft(
        primary_hue=gr.themes.colors.blue,
        neutral_hue=gr.themes.colors.slate,
        font=[gr.themes.GoogleFont("Inter"), "sans-serif"],
        font_mono=[gr.themes.GoogleFont("JetBrains Mono"), "monospace"],
    )
) as demo:
    
    gr.HTML("""
    <div style="
        background: white;
        border-radius: 16px;
        padding: 20px 28px;
        border: 1px solid #e2e8f0;
        display: flex;
        align-items: center;
        gap: 16px;
        margin-bottom: 8px;
    ">
        <div style="
            width:48px; height:48px;
            background: linear-gradient(135deg,#3b82f6,#1d4ed8);
            border-radius:12px;
            display:flex; align-items:center; justify-content:center;
            font-size:22px; flex-shrink:0;
        ">🏠</div>
        <div>
            <div style="font-size:1.3rem; font-weight:600; color:#0f172a; margin:0;">HouseWise AI</div>
            <div style="font-size:0.82rem; color:#64748b; margin-top:2px;">
                Valoración inmobiliaria inteligente · Madrid · Barcelona · Valencia
            </div>
        </div>
        <div style="
            margin-left:auto;
            background:#f0fdf4; border:1px solid #bbf7d0;
            border-radius:20px; padding:6px 14px;
            font-size:0.75rem; color:#166534;
            display:flex; align-items:center; gap:6px;
        ">
            <div style="
                width:7px; height:7px; border-radius:50%;
                background:#22c55e;
            "></div>
            En línea
        </div>
        <select id="model-select" style="
            background:#f8fafc; border:1px solid #e2e8f0;
            border-radius:8px; padding:8px 12px;
            font-size:0.82rem; color:#1d4ed8;
            font-weight:500; cursor:pointer; outline:none;
        " onchange="
            var el = document.getElementById('model-hidden-input');
            if(el) { el.value = this.value; el.dispatchEvent(new Event('input')); }
        ">
            <option value="Qwen2.5-72B">⚡ Qwen 2.5 72B</option>
            <option value="Llama-3.3-70B">🦙 Llama 3.3 70B</option>
        </select>
    </div>
    """)

    selected_model = gr.State("Qwen2.5-72B")  # ← PRIMERO, antes de todo
    
    model_hidden = gr.Textbox(
        value="Qwen2.5-72B",
        visible=False,
        elem_id="model-hidden-input",
    )
    model_hidden.change(fn=lambda m: m, inputs=model_hidden, outputs=selected_model)

    chatbot = gr.Chatbot(
        elem_id="chatbot",
        label="",
        show_label=False,
        height=480,
        avatar_images=(None, "🏠"),
        value=[{"role": "assistant", "content": WELCOME}],
    )

    with gr.Row():
        msg = gr.Textbox(
            elem_id="msg-input",
            placeholder=PLACEHOLDER,
            show_label=False,
            lines=3,
            max_lines=10,
            scale=5,
        )
        with gr.Column(scale=1, min_width=130):
            send_btn = gr.Button("Analizar →", elem_id="send-btn", variant="primary")
            clear_btn = gr.Button("Limpiar", elem_id="clear-btn")

    def user_message(message, history):
        if not message.strip():
            return "", history
        history = history or []
        history.append({"role": "user", "content": message})
        return "", history

    def bot_response(history, model_key):
        if not history:
            return history
        last_content = history[-1]["content"]
        if isinstance(last_content, list):
            last_user = last_content[0]["text"] if last_content else ""
        else:
            last_user = last_content
        history = history + [{"role": "assistant", "content": ""}]
        full_response = ""
        for chunk in process_message(last_user, history[:-2], model_key):
            full_response = chunk
            history[-1] = {"role": "assistant", "content": full_response}
            yield history

    def clear_chat():
        return [{"role": "assistant", "content": WELCOME}]

    msg.submit(user_message, [msg, chatbot], [msg, chatbot], queue=False).then(
        bot_response, [chatbot, selected_model], chatbot
    )
    send_btn.click(user_message, [msg, chatbot], [msg, chatbot], queue=False).then(
        bot_response, [chatbot, selected_model], chatbot
    )
    clear_btn.click(clear_chat, outputs=chatbot)

if __name__ == "__main__":
    demo.queue()
    demo.launch(
        server_name="0.0.0.0",
        server_port=7860,
        show_error=True,
    )