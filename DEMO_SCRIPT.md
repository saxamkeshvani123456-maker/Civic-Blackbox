# CIVIC BLACK BOX — 5-MINUTE HACKATHON DEMONSTRATION SCRIPT
## "Every Incident Leaves Evidence."

---

### EXECUTIVE SUMMARY FOR DEMONSTRATORS
Civic Black Box is an autonomous, open-source forensic intelligence platform designed for investigative journalists, municipal ombudsmen, and engineering auditors. When a major civic disaster strikes—such as urban inundation, bridge structural collapse, or water drainage failure—official press releases, public rumors, and fragmented reporting create epistemic confusion. 

Civic Black Box autonomously plans, gathers, cryptographically hashes, cross-examines, and graphs empirical public evidence from physical environmental satellites, hydrological models, civil infrastructure graphs, news APIs, and permanent web archives.

---

### DEMONSTRATION TARGET RECORDS
We present two complementary, fully authentic, persisted investigations:

| Investigation ID | Incident Scenario | Purpose in Demonstration | Key Verified Metrics |
| :--- | :--- | :--- | :--- |
| **`inv-041b35e0fc24`** | **Delhi Yamuna River Flooding (July 2024)** | **Flagship Comprehensive Dossier Walkthrough**: Complete multi-source evidence, dense knowledge graph, geospatial mapping, and grounded claim analysis. | • **4 Genuine Evidence Records**<br>• **9 Grounded Epistemic Claims** (100% verbatim quotes)<br>• **28 Graph Nodes & 41 Edges** (MultiDiGraph)<br>• **30 Mapped Infrastructure Assets** (OSM Overpass)<br>• **4 Chronological Timeline Events** |
| **`inv-0b17d2233ef4`** | **Bengaluru Bellandur Lake Overflow (May 2024)** | **Connector Reliability & Resiliency Audit Showcase**: Demonstrates system honesty when external upstreams experience rate limits or mirror downtime. | • **Coverage Status**: `PARTIAL_COVERAGE_DEGRADED`<br>• **Open-Meteo**: `LIVE_SUCCESS` (HTTP 200, Live Uncached)<br>• **OSM Overpass**: `FALLBACK_CACHE` (Mirror unavailable, offline fallback)<br>• **GDELT News**: `FAILED` (HTTP 429 Rate Limit)<br>• **GloFAS & Wayback**: `NOT_SELECTED`<br>• **Zero Fabrication**: No hallucinated articles or telemetry |

---

### PRE-DEMO SYSTEM STATUS CHECK
Before taking the stage, verify that backend and frontend daemons are active:
- **Frontend URL**: `http://localhost:3000`
- **Backend API**: `http://127.0.0.1:8000/docs`
- **Health Check**: `http://127.0.0.1:8000/api/v1/health` (Returns `healthy: MongoDB & Qdrant Connected`, Gemini `unconfigured`)
- **Active Browser Tab**: Open `http://localhost:3000`

---

## 5-MINUTE TIMED DEMONSTRATION RUNBOOK

```
[0:00 - 0:45] SEGMENT 1: The Epistemic Problem & Intake Console
[0:45 - 1:30] SEGMENT 2: Autonomous Orchestration & Connector Execution
[1:30 - 2:30] SEGMENT 3: Flagship Forensic Dossier (inv-041b35e0fc24)
[2:30 - 3:30] SEGMENT 4: Multi-Entity Knowledge Graph & Temporal Engine
[3:30 - 4:30] SEGMENT 5: Real-World Resiliency & The Reliability Audit (inv-0b17d2233ef4)
[4:30 - 5:00] SEGMENT 6: Dossier Export, Methodological Limits & Conclusion
```

---

### SEGMENT 1: The Problem & The Intake Console (0:00 – 0:45)
**Presenter Screen**: Browser opened at `http://localhost:3000`. Show the editorial dark slate and warm ivory interface with the system health badge (`HEALTHY: MONGO & QDRANT CONNECTED`).

**Narrative**:
> *"Good morning. When municipal crises occur—such as flash flooding, waterlogging, or structural bridge damage—public discourse instantly fractures into contradictory statements, political finger-pointing, and deleted announcements. Traditional investigation requires weeks of manually requesting sensor data, scouring satellite archives, and cross-checking news reports."*
>
> *"This is **Civic Black Box**. Our motto is simple: **'Every Incident Leaves Evidence.'**"*
>
> *"Civic Black Box is an autonomous forensic platform that cross-examines physical environmental telemetry against mapped civic infrastructure, public claims, and web archives. At the top of our interface, our system health telemetry verifies active connections to MongoDB and our persistent vector engine. Notice our honest transparency: Gemini RAG reasoning is explicitly marked **UNCONFIGURED** until an authorized API key is provided—we never fabricate artificial intelligence responses."*

**Presenter Action**:
- Point to the top status badge in the header.
- Point to the quick preset triggers: `Delhi Yamuna River Flooding (July 2024)`, `Barapullah Bridge Damage`, and `Bengaluru Lake Overflow (May 2024)`.

---

### SEGMENT 2: Autonomous Planning & Connector Architecture (0:45 – 1:30)
**Presenter Screen**: Click **`Delhi Yamuna River Flooding (July 2024)`** preset. Point out how the inquiry, coordinates, bounding box, and date range (`2024-07-01` to `2024-07-15`) populate automatically. Then click **`LAUNCH AUTONOMOUS INVESTIGATION`**.

**Narrative**:
> *"When we trigger an inquiry, the autonomous orchestrator does not query random internet searches. It classifies the incident category—in this case, `NATURAL_DISASTER_FLOODING`—and formulates a structured investigation plan across our 5 canonical connectors:"*
>
> 1. *"**Open-Meteo**: Atmospheric precipitation and soil moisture from ECMWF reanalysis."*
> 2. *"**Copernicus GloFAS**: River streamflow and discharge telemetry."*
> 3. *"**OpenStreetMap Overpass**: Physical infrastructure assets—culverts, bridges, and stormwater drains."*
> 4. *"**GDELT Global News**: Real-time broadcast and print media coverage."*
> 5. *"**Wayback Machine CDX & Extraction**: Permanent historical web archives and captured PDFs."*
>
> *"Every connector operates with enterprise-grade SSRF protection, strict timeout boundaries, and cryptographic SHA-256 evidence hashing."*

**Presenter Action**:
- Show the Live Workspace SSE stream smoothly ticking through `PLANNING` $\rightarrow$ `COLLECTING_EVIDENCE` $\rightarrow$ `ANALYZING_CLAIMS` $\rightarrow$ `IDENTIFYING_GAPS` $\rightarrow$ `COMPLETED`.
- Alternatively, open the completed investigation **`inv-041b35e0fc24`** from the History drawer.

---

### SEGMENT 3: The Flagship Forensic Dossier (1:30 – 2:30)
**Presenter Screen**: Navigate to completed investigation dossier **`inv-041b35e0fc24`**.

**Narrative**:
> *"Let's examine the generated forensic report. It is organized into 12 structured investigative sections."*
>
> *"In **Section 01: Executive Summary**, our multi-source empirical confidence score is computed directly from sensor corroboration—not LLM intuition."*
>
> *"In **Section 03: Epistemic Claims Analysis**, we enforce strict epistemology. Every factual claim is classified into one of three rigid tiers:*
> - *`OBSERVATION`: Direct physical sensor telemetry.*
> - *`REPORTED_CLAIM`: Verified journalistic or media report.*
> - *`ALLEGATION`: Unverified public statement.*
>
> *Every single claim is anchored to an exact verbatim quote and its immutable cryptographic evidence ID. Notice our claim cross-examination: when ECMWF records 79.1 mm of rainfall at Delhi Safdarjung and GloFAS simulates 630 $m^3/s$ river discharge, these physical observations directly verify reported waterlogging claims."*
>
> *"In **Section 04: Supporting Evidence**, every piece of evidence displays its SHA-256 checksum, license terms, provider, and verified upstream query URL."*
>
> *"In **Section 07: Geographic Findings**, our Leaflet map plots the exact geographic incident anchor alongside 30 physical infrastructure assets extracted via OpenStreetMap Overpass, including arterial bridges, culverts, and low-lying bypass routes."*

**Presenter Action**:
- Scroll to Section 03: Show the green `OBSERVATION` and amber `REPORTED_CLAIM` badges with verbatim quotes.
- Scroll to Section 04: Show the SHA-256 hashes and cache verification tags (`[LIVE UPSTREAM]` vs `[VERIFIED CACHE]`).
- Scroll to Section 07: Pan and zoom the Leaflet map to show mapped bridge and drainage features.

---

### SEGMENT 4: Knowledge Graph & Temporal Intelligence (2:30 – 3:30)
**Presenter Screen**: Scroll to **Section 05: Knowledge Graph & Multi-Entity Topology**.

**Narrative**:
> *"One of Civic Black Box's most powerful capabilities is its genuine Knowledge Graph Engine, built on NetworkX MultiDiGraph."*
>
> *"This graph models 28 entities across 8 types—including Investigations, Incidents, Locations, Providers, Evidence Documents, Claims, Timeline Events, and Public Authorities—connected by 41 typed relationships such as `SUPPORTS`, `REPORTED_BY`, `LOCATED_AT`, and `DERIVED_FROM`."*
>
> *"Because we use a MultiDiGraph architecture, multiple concurrent relationships between the same entities never overwrite one another. Clicking any node opens our side Inspector drawer, displaying cryptographic hashes, entity attributes, and confidence scores. Clicking any edge displays the exact supporting evidence IDs that justify the connection."*
>
> *"Notice the prominent **Epistemic Boundary Banner**: graph connectivity reflects documentation topology, not legal culpability. Responsible public authorities—such as the Delhi Jal Board or PWD—are modeled strictly as official document custodians."*
>
> *"Under the **Temporal Intelligence** tab, our engine distinguishes between physical incident occurrence timestamps and retrospective crawler capture timestamps. Every event carries an explicit temporal precision badge: `EXACT`, `RANGE`, or `UNKNOWN`. We enforce a strict zero date-fabrication policy."*

**Presenter Action**:
- Click and drag a graph node on the SVG canvas to demonstrate physics relaxation.
- Click a node (e.g. `doc-delhi-meteo-01` or `loc-delhi-yamuna`) to open the Node Inspector drawer.
- Click an edge to reveal the Edge Inspector with supporting evidence IDs.
- Switch to the **Temporal Intelligence** tab to show the chronological timeline with precision badges.

---

### SEGMENT 5: Real-World Resiliency & The Reliability Audit (3:30 – 4:30)
**Presenter Screen**: Open completed investigation **`inv-0b17d2233ef4`** (Bengaluru Bellandur Lake Overflow) via the URL bar (`http://localhost:3000/?inv=inv-0b17d2233ef4`) or History drawer.

**Narrative**:
> *"In the real world, APIs fail, news servers rate-limit, and upstream mirrors experience downtime. Most AI demos hide these failures or fabricate fake data to look complete. Civic Black Box takes the opposite approach: **radical empirical honesty**."*
>
> *"Look at this fresh investigation for the Bengaluru Bellandur Lake Overflow. At the top of the dossier, you immediately see our prominent **Coverage Warning Banner**: `COVERAGE STATUS: PARTIAL_COVERAGE_DEGRADED (NOT FULLY LIVE)`."*
>
> *"In **Section 02: Connector Reliability & Source Audit**, our engine provides an exhaustive provenance ledger for all 5 canonical connectors:*
> 1. *`Open-Meteo`: **`LIVE_SUCCESS`** (HTTP 200, genuine uncached upstream fetch).*
> 2. *`OpenStreetMap Overpass`: **`FALLBACK_CACHE`** (HTTP 200, upstream mirror was degraded, so verified local cache was transparently utilized with clear labeling).*
> 3. *`GDELT Global News`: **`FAILED`** (HTTP 429, upstream rate limit exceeded after bounded exponential backoff retries).*
> 4. *`GloFAS` and `Wayback CDX`: **`NOT_SELECTED`** (Tailored planner omitted them for this specific urban drainage category).*
>
> *"Because GDELT returned HTTP 429, the engine collected **zero fake news articles**. Because Overpass used fallback cache, its evidence is prominently marked `[FALLBACK CACHE RECORD] (OFFLINE SNAPSHOT)`. The investigation completes successfully with partial coverage, honestly reporting what was verified and what could not be retrieved."*

**Presenter Action**:
- Highlight the amber banner at the top: `PARTIAL_COVERAGE_DEGRADED`.
- Walk through the Section 02 table: Point to the green `LIVE_SUCCESS`, amber `FALLBACK_CACHE`, red `FAILED` with HTTP 429 error details, and gray `NOT_SELECTED` badges.
- Show the fallback label in Section 04: `[FALLBACK CACHE RECORD] (OFFLINE SNAPSHOT)`.

---

### SEGMENT 6: Dossier Export, Methodological Limits & Closing (4:30 – 5:00)
**Presenter Screen**: Scroll to Section 08 (Missing Information / Data Gaps), Section 12 (Methodological Limits), and click the Print button in the header.

**Narrative**:
> *"In **Section 08: Missing Information**, the platform identifies structural data gaps—such as missing municipal pump station telemetry or culvert desilting logs—informing ombudsmen of what public records are unaccounted for."*
>
> *"Finally, every dossier is preserved immutably in MongoDB, rendered with responsive typography, and printable as an executive dossier with full CSS print formatting."*
>
> *"To summarize: Civic Black Box bridges the gap between public confusion and verifiable empirical truth using open data, cryptographic provenance, multi-entity graph intelligence, and radical honesty. Thank you."*

**Presenter Action**:
- Click the **Print** icon in the header to show the clean print preview.
- End presentation and invite judges' questions.

---

## JUDGES' Q&A CHEAT SHEET

### Q1: "What prevents Civic Black Box from hallucinating claims or facts?"
> **Answer**: *"We enforce a strict deterministic epistemic pipeline. Every claim must have a verbatim quote extracted from an immutable evidence record hashed with SHA-256. If a claim cannot be directly grounded in a retrieved document, it is rejected. Furthermore, we maintain strict epistemic separation: physical sensor readings are tagged `OBSERVATION`, news stories are tagged `REPORTED_CLAIM`, and unverified statements are tagged `ALLEGATION`."*

### Q2: "Why is Gemini RAG listed as UNCONFIGURED?"
> **Answer**: *"Civic Black Box was engineered with strict empirical integrity. The platform features a complete vector retrieval pipeline built on persistent Qdrant with 768-dimensional embeddings. However, unless an authentic GEMINI_API_KEY is supplied in the environment, we intentionally refuse to mock embeddings or fabricate AI summaries. The system functions deterministically using its core analytical engine and honestly reports RAG as unconfigured."*

### Q3: "How do you handle rate-limiting and external API downtime?"
> **Answer**: *"Every connector inherits from our BaseConnector with automated bounded retries, exponential backoff, rate limiting, and 90-day local caching. When an upstream API like GDELT rate-limits with HTTP 429 or an Overpass mirror experiences 502/ConnectErrors, our engine gracefully falls back to verified cache or records an honest FAILED status without crashing or halting the rest of the investigation."*

### Q4: "How does the Knowledge Graph differ from standard relationship databases?"
> **Answer**: *"We utilize a NetworkX MultiDiGraph architecture. Real-world civic evidence often involves multiple concurrent relationships between the same entities (e.g., a document can both `SUPPORT` and `CITE` an event). A standard DiGraph would overwrite the earlier relationship, but our MultiDiGraph preserves all parallel edges with typed provenance, confidence scores, and supporting evidence references."*

---

## SYSTEM STARTUP INSTRUCTIONS (FOR REPRODUCIBILITY)

### Backend Startup:
```bash
cd C:\Users\HP\Desktop\code\CivicBlackBox\backend
.\.venv\Scripts\Activate.ps1
$env:PYTHONPATH = "C:\Users\HP\Desktop\code\CivicBlackBox\backend"
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Frontend Startup:
```bash
cd C:\Users\HP\Desktop\code\CivicBlackBox\frontend
npm run dev
```

### Run Verification Test Suites:
```bash
# 1. Full Connector Reliability Audit Test Suite (5/5 Passed)
python backend/scripts/test_connector_reliability_audit.py

# 2. Knowledge Graph & Temporal Intelligence Test Suite (6/6 Passed)
python backend/scripts/test_knowledge_graph_and_temporal.py

# 3. Frontend & Backend Integration E2E Test Suite (7/7 Passed)
python backend/scripts/test_frontend_e2e_integration.py

# 4. Master Regression Test Suite (11/11 Passed)
python backend/scripts/run_regression_suite.py
```
