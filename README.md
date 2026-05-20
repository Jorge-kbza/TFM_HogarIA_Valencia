<div align="center">

# 🏠 Inmovaloria

### Sistema de Valoración Inmobiliaria Inteligente con IA Explicable y Open Data Valencia

**_"Saber qué vale un piso. Y por qué."_**

[![Web](https://img.shields.io/badge/web-inmovaloria.com-1F3864?style=for-the-badge)](https://inmovaloria.com)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev/)
[![Docker](https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://www.docker.com/)
[![Elastic](https://img.shields.io/badge/Elastic-8.13-005571?style=for-the-badge&logo=elastic&logoColor=white)](https://www.elastic.co/)

</div>

---

## 📖 Sobre el proyecto

**Inmovaloria** es una plataforma web pública que estima el precio justo de cualquier inmueble en Valencia, detecta si está sobrevalorado o si es una ganga, y lo **explica** al usuario en lenguaje natural.

A diferencia de los AVMs comerciales (Tinsa Digital, Cassandra AI, Invisor) que son cajas negras institucionales orientadas a inversores, Inmovaloria es **gratuito, accesible y transparente**: cada predicción viene acompañada de los factores SHAP que la determinan, traducidos a recomendaciones por un LLM.

> Proyecto Final del Ciclo Formativo de Inteligencia Artificial y Big Data del **IES Abastos** (Curso 2025/26) y candidato al **Concurso de Aplicaciones con Open Data Valencia** del Ayuntamiento de València.

### 🎯 El problema

- Idealista y Fotocasa muestran precios, **no los explican**.
- Los AVMs profesionales son cajas negras a 200 €/mes inaccesibles para el ciudadano.
- Los datos abiertos del Ayuntamiento (vulnerabilidad, transporte, zonas verdes) están aislados y nadie los cruza con el precio.

### 💡 La solución

Cuatro ingredientes que rara vez aparecen juntos:

| | |
|---|---|
| 🤖 **Modelo XGBoost** | 25.949 inmuebles, R² 0.808, MAPE 15.26 % |
| 🏛️ **Open Data Valencia** | 7 datasets: vulnerabilidad, transporte, zonas verdes, colegios... |
| 💬 **LLM conversacional** | Llama-3.3-70B traduce SHAP a recomendaciones naturales |
| 📊 **Stack ELK + Redis** | Monitorización real y caché con refresh probabilístico |

---

## 📸 Capturas

> _Estas imágenes pueden añadirse en `docs/images/` y enlazarse aquí._

| Página principal | Resultado con SHAP | Dashboard Kibana |
|:---:|:---:|:---:|
| ![home](docs/images/home.png) | ![shap](docs/images/shap.png) | ![kibana](docs/images/kibana.png) |

---

## ✨ Características principales

- 🤖 **Predicción explicable** — XGBoost + SHAP TreeExplainer (top 5 factores con impacto en €).
- 🏘️ **Enriquecimiento Open Data** — 7 datasets del Ayuntamiento integrados vía Haversine vectorizado y spatial joins.
- 🗺️ **Mapa interactivo** — Leaflet con capas conmutables (transporte, colegios, zonas verdes, vulnerabilidad por barrio).
- 💬 **Chat conversacional** — Llama-3.3-70B vía HuggingFace, streaming token a token con SSE.
- 🚨 **Detección de anomalías** — Isolation Forest detecta inmuebles atípicos con interpretación natural.
- ⚡ **Caché Redis avanzada** — TTL 96 h, refresh probabilístico (anti _thundering herd_), single-flight. **14 s → 1 ms**.
- 📊 **Stack ELK completo** — Filebeat + Elasticsearch + Kibana con dashboard de uso real.
- 🔒 **Privacy by Design** — pseudonimización SHA-256 de la IP, sin cookies, RGPD-compliant.
- ⚖️ **EU AI Act compliant** — clasificado como Limited Risk (Art. 50) con transparencia explícita.
- 🐳 **Todo dockerizado** — `docker compose up -d` y a producción.

---

## 🏗️ Arquitectura

```
                       ┌────────────────────────────┐
                       │     Usuario (navegador)    │
                       │       inmovaloria.com      │
                       └─────────────┬──────────────┘
                                     │ HTTP
                                     ▼
                       ┌────────────────────────────┐
                       │  Nginx — reverse proxy     │
                       └──────┬──────────────┬──────┘
                  /api/*      │              │  /
                              ▼              ▼
              ┌─────────────────────┐  ┌─────────────────┐
              │  Frontend React 18  │  │ FastAPI (API)   │
              │  + Leaflet + Tailw. │  │ uvicorn :8000   │
              └─────────────────────┘  └────────┬────────┘
                                                │
       ┌────────────────┬─────────────┬─────────┼──────────────┐
       ▼                ▼             ▼         ▼              ▼
  ┌──────────┐   ┌────────────┐  ┌─────────┐  ┌────────┐  ┌─────────┐
  │ XGBoost  │   │ SHAP       │  │ Apify   │  │ Redis  │  │ Llama   │
  │ + IsoFor │   │ TreeExpl.  │  │ Cloud   │  │  96h   │  │ 3.3-70B │
  └──────────┘   └────────────┘  └─────────┘  └────┬───┘  └─────────┘
                                                   │
                       eventos JSON → logs/api_events.log
                                                   │
                                                   ▼
                                       ┌──────────────────┐
                                       │  Filebeat 8.13   │
                                       └────────┬─────────┘
                                                ▼
                                       ┌──────────────────┐         ┌────────────┐
                                       │  Elasticsearch   │ ◄────── │  Kibana    │
                                       └──────────────────┘         └────────────┘
```

---

## 🛠️ Stack tecnológico

<details open>
<summary><b>Backend / Modelado</b></summary>

- **Python 3.12** · FastAPI · Uvicorn · Pydantic
- **pandas · NumPy · GeoPandas** — ETL y enriquecimiento
- **XGBoost · scikit-learn** — modelo de regresión
- **SHAP TreeExplainer** — explicabilidad
- **Isolation Forest** — detección de anomalías

</details>

<details open>
<summary><b>Frontend</b></summary>

- **React 18 + Vite + TailwindCSS**
- **Leaflet + react-leaflet** — mapa interactivo
- **Recharts** — gráficas SHAP

</details>

<details open>
<summary><b>Datos y APIs externas</b></summary>

- **Idealista18** — dataset de entrenamiento (25.949 inmuebles)
- **Open Data Valencia** — 7 datasets (vulnerabilidad, transporte, parques, colegios...)
- **Apify** — scraping en producción de Idealista
- **Llama-3.3-70B** vía HuggingFace Router

</details>

<details open>
<summary><b>Infraestructura</b></summary>

- **Docker + Docker Compose** — 6 servicios orquestados
- **Redis 7** — caché con refresh probabilístico
- **Elasticsearch + Kibana + Filebeat** (ELK 8.13) — observabilidad
- **Nginx** — reverse proxy
- **VPS Contabo** + **Porkbun** (dominio `inmovaloria.com`)
- **GitHub Actions** — CI con pytest

</details>

---

## 🚀 Quick Start

### Requisitos

- Docker + Docker Compose
- Node 20+ (para build del frontend)
- Cuentas en [Apify](https://apify.com) y [HuggingFace](https://huggingface.co) (planes gratuitos)

### Instalación

```bash
# 1. Clonar el repositorio
git clone git@github.com:Jorge-kbza/TFM_HogarIA_Valencia.git
cd TFM_HogarIA_Valencia

# 2. Configurar variables de entorno
cp .env.example .env
# Editar .env y rellenar:
#   APIFY_TOKEN=...
#   HF_TOKEN=...
#   REDIS_URL=redis://redis:6379

# 3. Construir el frontend
cd frontend && npm install && npm run build && cd ..

# 4. Levantar todos los servicios
docker compose up -d --build
```

### Acceso a los servicios

| Servicio | URL | Puerto |
|---|---|---|
| 🌐 Frontend | `http://localhost:81` | 81 |
| 🔌 API (Swagger) | `http://localhost:8000/docs` | 8000 |
| 📊 Kibana | `http://localhost:5601` | 5601 |
| 🔍 Elasticsearch | `http://localhost:9200` | 9200 |
| 💾 Redis | `localhost:6379` | 6379 |

> 💡 **En producción** los puertos 5601 y 9200 deben quedar cerrados al exterior y accederse solo vía túnel SSH: `ssh -L 5601:localhost:5601 user@vps`.

---

## 🔌 API REST

La API expone 6 endpoints documentados automáticamente en `/docs` (Swagger) y `/redoc`.

| Método | Endpoint | Descripción |
|:---:|---|---|
| `GET` | `/health/` | Healthcheck del sistema y carga de modelos |
| `POST` | `/api/v1/valuation` | Valoración + top 5 SHAP factors |
| `POST` | `/api/v1/anomaly` | Detección de anomalías (Isolation Forest) |
| `GET` | `/api/v1/context?lat=&lon=` | Contexto Open Data del entorno geográfico |
| `POST` | `/api/v1/scrape` | Scraping de URL de Idealista (con caché Redis) |
| `POST` | `/api/v1/explain` | Chat conversacional con LLM (SSE streaming) |

### Ejemplo: valoración de un piso

```bash
curl -X POST http://localhost:8000/api/v1/valuation \
  -H "Content-Type: application/json" \
  -d '{
    "city": "Valencia",
    "announced_price": 185000,
    "sqm_built": 75,
    "rooms": 3,
    "bathrooms": 1,
    "latitude": 39.4699,
    "longitude": -0.3763,
    "year_built": 1978,
    "has_elevator": true
  }'
```

```json
{
  "estimated_price": 162000,
  "deviation_pct": 14.2,
  "verdict": "sobrevalorado",
  "top_factors": [
    { "feature": "distancia al centro", "impact_eur": -8500, "direction": "down" },
    { "feature": "calidad catastral",   "impact_eur":  6200, "direction": "up"   },
    ...
  ]
}
```

---

## 📁 Estructura del repositorio

```
inmovaloria/
├── api/                          # API REST FastAPI
│   ├── main.py                   # App + middleware de errores
│   ├── logger.py                 # Logger estructurado JSON → ELK
│   ├── cache.py                  # Capa Redis: TTL, refresh prob., single-flight
│   ├── routers/                  # health, valuation, anomaly, context, scrape, explain
│   ├── schemas/                  # Pydantic models
│   └── tests/                    # pytest suite
├── etl/                          # Pipeline ETL
│   ├── cleaner.py
│   ├── enricher.py               # Enriquecimiento Open Data + get_context
│   ├── feature_engineering.py
│   └── run_etl.py
├── models/                       # Capa ML
│   ├── train_xgboost.py
│   ├── explainability.py         # SHAP + ModelArtifacts Singleton
│   └── anomaly_detection.py      # Isolation Forest
├── frontend/                     # SPA React 18 + Vite
│   └── src/components/           # InputPanel, ResultPanel, ChatPanel, MapView
├── elk/
│   └── filebeat.yml              # Config Filebeat → Elasticsearch
├── logs/
│   └── api_events.log            # JSON estructurado leído por Filebeat
├── data/
│   ├── raw/idealista18/          # Dataset de entrenamiento
│   ├── raw/opendata/             # 7 datasets Open Data Valencia
│   └── models/                   # *.pkl artifacts
├── docker-compose.yml            # 6 servicios
├── Dockerfile                    # Imagen de la API
└── requirements.txt
```

---

## 📊 Resultados del modelo

| Métrica | Baseline | **Optimizado** | Mejora |
|:---|:---:|:---:|:---:|
| MAE (€/m²) | 251 | **242** | −3.6 % |
| RMSE (€/m²) | 380 | **370** | −2.6 % |
| R² | 0.797 | **0.808** | +1.4 % |
| MAPE (%) | 15.82 % | **15.26 %** | −3.5 % |

**Top 5 features por importancia (gain):**

1. 🏗️ Calidad catastral — **17.93 %**
2. 📍 Precio medio de la zona (`zone_price_index`) — **13.52 %**
3. 🏊 Piscina — **7.44 %**
4. 🚶 Distancia al centro — **5.98 %**
5. 🚿 Ratio baños/habitaciones — **4.99 %**

---

## 🔥 Highlights técnicos

### Caché Redis con refresh probabilístico

```python
# api/cache.py
def _should_refresh(timestamp_cached: float) -> bool:
    """
    Probabilistic Early Expiration:
        P(refresh) = exp(-(ttl_restante) / (β · scrape_time))
    Evita thundering herd cuando el TTL expira.
    """
    remaining = REDIS_TTL - (time.time() - timestamp_cached)
    if remaining <= 0:
        return True
    return random.random() < math.exp(-remaining / (BETA * SCRAPE_TIME))
```

**Impacto real en producción:**
- ❌ Cache miss → **14.052 ms** (llamada real a Apify)
- ✅ Cache hit → **251 ms** (Redis + deserialización)
- ✅ Cache hit en mismo proceso → **1 ms**

### Single-flight

Si dos peticiones llegan a la vez con la misma URL, solo se lanza un scraping a Apify; la segunda espera con `asyncio.Event` y lee de Redis cuando termina.

### Stack ELK con eventos de negocio

En lugar de logear HTTP plano (método, ruta, status), se logean **eventos de negocio**:

```json
{
  "timestamp": "2026-05-19T16:59:41.629Z",
  "event_type": "valuation",
  "barrio": "El Pla del Real",
  "precio_anunciado": 440000,
  "precio_estimado": 360707,
  "desviacion_pct": 21.98,
  "veredicto": "sobrevalorado",
  "top_shap_feature": "distancia al centro de la ciudad",
  "ip_hash": "c9fdf04b4b43547d"
}
```

→ Kibana se convierte en una herramienta de inteligencia de producto, no en un panel de health checks.

---

## ⚖️ Marco legal

Diseñado desde el primer día para cumplir la normativa europea:

| Normativa | Categoría | Mecanismo |
|---|---|---|
| **EU AI Act (UE 2024/1689)** | Limited Risk (Art. 50) | Transparencia + SHAP |
| **RGPD (UE 2016/679)** | Pseudonimización (Art. 25) | IP → SHA-256 |
| **RGPD Art. 22** | Derecho a explicación | SHAP + LLM natural |
| **RGPD Art. 5.1.c** | Minimización | Sin cookies, sin tracking |

---

## 🗺️ Roadmap

- [x] Pipeline ETL + modelo XGBoost
- [x] API REST con FastAPI
- [x] Frontend React + Leaflet
- [x] Scraping vía Apify
- [x] Caché Redis con refresh probabilístico
- [x] Stack ELK + dashboard Kibana
- [x] Despliegue en VPS con dominio propio
- [ ] HTTPS con Let's Encrypt
- [ ] Nginx dockerizado
- [ ] Reentrenamiento periódico con job de Apify
- [ ] Embeddings NLP sobre descripciones (sentence-transformers)
- [ ] Predicción temporal LSTM/Prophet
- [ ] Extensión a Alicante y Castellón
- [ ] i18n: valenciano e inglés

---

## 👤 Autor

**Jorge Kbza**
Ciclo Formativo de Grado Superior — Inteligencia Artificial y Big Data
IES Abastos · Grupo 8IA · Curso 2025/26

---

## 🙏 Agradecimientos

- 🏛️ **Ayuntamiento de Valencia** — por mantener el Portal de Datos Abiertos público y bien documentado, y por organizar el concurso de aplicaciones con Open Data Valencia.
- 🎓 **IES Abastos** — y especialmente al tutor del Proyecto Final por el acompañamiento y la libertad.
- 💚 **Comunidad open source** — pandas, scikit-learn, XGBoost, SHAP, FastAPI, React, Docker, Elastic, Redis... sin las cuales nada de esto sería posible.

---

## 📄 Licencia

Por definir. El código del proyecto es académico y de uso no comercial mientras no se establezca licencia explícita.

---

<div align="center">

**[🌐 inmovaloria.com](https://inmovaloria.com)** · **[📧 Contacto](#)** · **[🐛 Issues](https://github.com/Jorge-kbza/TFM_HogarIA_Valencia/issues)**

</div>