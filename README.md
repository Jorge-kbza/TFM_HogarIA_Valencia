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

Cada predicción viene acompañada de los factores SHAP que la determinan, traducidos a recomendaciones por un LLM.

> Proyecto Final del Ciclo Formativo de Inteligencia Artificial y Big Data del **IES Abastos** (Curso 2025/26) y candidato al **Concurso de Open Data Valencia** del Ayuntamiento de València.

### 🎯 El problema

- Idealista y Fotocasa muestran precios, **no los explican**.
- Los AVMs profesionales son cajas negras a 200 €/mes inaccesibles para el ciudadano.
- Los datos abiertos del Ayuntamiento (vulnerabilidad, transporte, zonas verdes) están aislados y nadie los cruza con el precio.

### 💡 La solución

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

## 🚀 Quick Start

### Requisitos

- Docker + Docker Compose
- Node 20+ (para build del frontend)
- Cuentas en [Apify](https://apify.com), [HuggingFace](https://huggingface.co) y [Groq](https://groq.com/) (planes gratuitos)

### Instalación

```bash
# 1. Crear venv
python3 -m venv .venv
source .venv/bin/activate

# 2. Instalar dependencias
pip install numpy pandas loguru scikit-learn shapely

# 3. Entrenar modelos a partir del csv usando python
python3 setup.py

# 4. Configurar variables de entorno
nano .env
# Rellenar:
#   APIFY_TOKEN=...
#   HF_TOKEN=...
#   GROQ_API_KEY=...

# 5. Construir el frontend
cd frontend && npm install && npm run build && cd ..

# 6. Levantar todos los servicios
docker compose up -d --build
```

### Acceso a los servicios

| Servicio | URL | Puerto |
|---|---|---|
| 🌐 Frontend | `http://localhost:81` | 81 |
| 🔌 API (Swagger) | `http://localhost:8000/docs` | 8000 |
| 📊 Kibana | `http://localhost:5601` | 5601 |
| 🔍 Elasticsearch | `http://localhost:9200` | 9200 |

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

**Jorge Cabeza**
Ciclo Formativo de Grado Superior — Inteligencia Artificial y Big Data
IES Abastos · Grupo 8IA · Curso 2025/26

---

## 🙏 Agradecimientos

- 🏛️ **Ayuntamiento de Valencia** — Por mantener el Portal de Datos Abiertos público y bien documentado.
- 🎓 **IES Abastos** — Todos los profesores y especialistas por enseñarme a lo largo del curso.
- 💚 **Comunidad open source** — Pandas, scikit-learn, XGBoost, SHAP, FastAPI, React, Docker, Elastic, Redis... sin las cuales nada de esto sería posible.

---

## 📄 Licencia

Por definir. El código del proyecto es académico y de uso no comercial mientras no se establezca licencia explícita.

---

<div align="center">

**[🌐 inmovaloria.com](https://inmovaloria.com)** · **[📧 Contacto](https://www.linkedin.com/in/jorge-cabeza-campos-281b31308)** · **[🐛 Issues](https://github.com/Jorge-kbza/TFM_HogarIA_Valencia/issues)**

</div>
