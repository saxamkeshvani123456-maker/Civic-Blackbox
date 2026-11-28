# Civic Black Box: Complete System Architecture

## 1. High-Level Vision
Civic Black Box is an autonomous, evidence-first civic investigation engine. It investigates real-world civic failures (floods, bridge damage, water supply disruptions, pollution, project delays) using genuine public records, satellite/weather reanalyses, infrastructure geometry, and accredited journalism.

---

## 2. Technical Stack (Phase 1 Baseline)

### Backend
- **Framework:** FastAPI 0.115+ (Python 3.11+)
- **Primary Database:** MongoDB 7.0+ using PyMongo 4.13+ GA Async API (`from pymongo import AsyncMongoClient`)
- **Vector Database:** Qdrant 1.12+ using `AsyncQdrantClient` (`from qdrant_client import AsyncQdrantClient`)
- **AI Agent:** Google GenAI SDK (`google-genai==2.34.0`) with `gemini-3.8-flash`
- **Embeddings:** `gemini-embedding-2` explicitly aligned to 768 dimensions
- **Graph Topology:** NetworkX 3.4+ (`MultiDiGraph`)
- **HTTP / Parsers:** HTTPX (Async HTTP/2), PyMuPDF (fitz), BeautifulSoup4

### Frontend
- **Framework:** Next.js 16 (App Router, Turbopack, React 19)
- **Styling:** Tailwind CSS 3.4+ & Lucide React
- **Geospatial:** Leaflet 1.9.4 & React-Leaflet 5.0 with OpenStreetMap tiles
- **Knowledge Graph:** Cytoscape.js 3.30+

---

## 3. Epistemic Classification Framework

Source Types and Claim Statuses are strictly decoupled:

### Source Types (Origin)
- `OFFICIAL_GOVERNMENT_RECORD` (Gazette, tender, audit report, circular)
- `SENSOR_INSTRUMENT_DATA` (Open-Meteo ERA5, river discharge, seismic station, OpenAQ)
- `PUBLIC_NEWS_MEDIA` (Accredited investigative press, GDELT 2.0)
- `CITIZEN_OR_COMMUNITY_SUBMISSION` (User uploads, grassroots filings)
- `ACADEMIC_OR_NGO_REPORT` (Independent laboratory studies, civil society audits)

### Claim Epistemic Statuses (Truth & Grounding)
- `SOURCE_ATTRIBUTED`: Accurately reflects an identified source; uncorroborated single source.
- `CORROBORATED`: Confirmed by >= 2 independent, non-affiliated source origins.
- `ALLEGATION_UNVERIFIED`: Official, contractor, or political statement without independent physical verification.
- `CITIZEN_SUBMISSION_UNVERIFIED`: Unverified submission from the public.
- `CONFLICTING`: Methodologically comparable but discordant claims between reputable sources.
- `NOT_FOUND_IN_SEARCHED_SOURCES`: Searched public registries yielded no accessible records. Never implies intentional withholding or corruption.

---

## 4. Non-Destructive Startup Architecture
- Vector collections are checked with `await client.collection_exists(...)` before initialization.
- Collections are **never** recreated or dropped during server startup.
- All MongoDB collections use sparse, compound indexes ensuring tenant/incident isolation.
