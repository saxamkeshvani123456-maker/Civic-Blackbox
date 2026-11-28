# External Civic API Integration Checklist

Every proposed data source below has been audited and smoke-tested against live production endpoints:

| Service | Endpoint | Authentication | Rate Limit | License / Attribution | Integration Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Open-Meteo Historical Archive** | `https://archive-api.open-meteo.com/v1/archive` | None (Free) | 10k calls/day | CC BY 4.0 (Open-Meteo) | **Live Verified (HTTP 200)** |
| **Open-Meteo Flood API** | `https://flood-api.open-meteo.com/v1/flood` | None (Free) | 10k calls/day | CC BY 4.0 (Copernicus GloFAS) | **Live Verified (HTTP 200)** |
| **OSM Overpass API** | `https://overpass-api.de/api/interpreter` | None (Free) | Fair use (~2 req/s) | ODbL ("© OpenStreetMap contributors") | **Live Verified (with mirror rotation)** |
| **USGS Earthquake API** | `https://earthquake.usgs.gov/fdsnws/event/1/query` | None (Free) | Unrestricted fair use | Public Domain (USGS) | **Live Verified (HTTP 200)** |
| **Wayback CDX API** | `https://web.archive.org/cdx/search/cdx` | None (Free) | Fair use | Internet Archive terms | **Live Verified (HTTP 200)** |
| **GDELT 2.0 DOC API** | `https://api.gdeltproject.org/api/v2/doc/doc` | None (Free) | ~1 call per 5s (Aggressive IP burst limit) | Open Research Access | **Live Verified (Requires exponential backoff & 90-day window)** |
| **OpenAQ v3 API** | `https://api.openaq.org/v3/locations` | Free API Key | 2,000 calls/day | Dynamic per provider (`provider.license`) | **Specification Verified** |
| **data.gov.in (OGD India)** | `https://api.data.gov.in/resource/{id}` | Free API Key | 1,000 calls/hour | NDSAP / Open Government License India | **Specification Verified** |

---

## Technical Routing Safeguards
1. **Open-Meteo Historical Model Specifications (Official Reference):**
   - **ECMWF IFS:** 9 km spatial resolution, hourly temporal resolution, historical coverage from 2017-01-01 onwards, updated every 6 hours with no availability delay. Operational analysis from ECMWF Integrated Forecasting System (IFS) (not to be confused with IFS Analysis Long-Window).
   - **ERA5:** 0.25° (~25 km) spatial resolution, hourly, historical coverage from 1940-01-01 onwards. Fifth-generation ECMWF global atmospheric reanalysis.
   - **ERA5-Land:** 0.1° (~11 km) spatial resolution, hourly, historical coverage from 1950-01-01 onwards. Surface variables only; does not provide precipitation/rain hourly series.
   - **Best Match:** Dynamic multi-model blend combining the highest resolution model available for the requested coordinates and date (~9 km to ~25 km).
2. **Open-Meteo Flood API Specifications (Official Reference):**
   - **Supported Models via `models` parameter:**
     - `seamless_v4`: Seamlessly combines GloFAS v4 consolidated reanalysis, interim runs, and operational forecasts.
     - `consolidated_v4`: GloFAS v4 consolidated reanalysis, officially documented from 1984-01-01 through 2022-07-31.
     - `forecast_v4`: Operational forecast horizon and archived forecast records.
   - **Spatial Resolution:** 0.05° (~5 km grid cell).
   - **Temporal Resolution:** Daily (`daily=river_discharge`).
   - **Units:** `m³/s` (cubic meters per second). Missing values preserved as `None` (never imputed as 0).
   - **Documented Data Regimes (Per-Record & Per-Period Classification):**
     - `CONSOLIDATED_REANALYSIS`: Strictly assigned only when the model is supported and the date falls within the documented consolidated reanalysis window (1984-01-01 to 2022-07-31).
     - `FORECAST`: Genuine real-time operational forecast output (`date > today_utc`).
     - `ARCHIVED_FORECAST`: Only when historical forecast run cycle / initialization provenance is established.
     - `DATA_REGIME_UNVERIFIED`: Assigned to past post-July-2022 dates (e.g. July 2024) where the API returns numerical discharge values but omits run initialization metadata, cycle timestamps, or interim reanalysis flags.
   - **Hydrological Caveat:** Modeled river discharge measures upstream drainage streamflow within a ~5 km grid cell. It does not provide direct evidence of localized street waterlogging or pluvial municipal drainage overflows.
3. **GDELT 2.0 DOC API Specifications (Official Reference):**
   - **Endpoint:** `https://api.gdeltproject.org/api/v2/doc/doc`
   - **Supported Query Mode:** `mode=artlist` with `format=json`, bounded `maxrecords` (1 to 250).
   - **Rolling 3-Month Search Window:** The GDELT DOC 2.0 API indexes live global media coverage within a rolling ~90-day window. Queries with `start_datetime < (now - 90 days)` are immediately intercepted and rejected with `HISTORICAL_SEARCH_UNSUPPORTED`. Historical incident research older than 90 days is marked for future Wayback Machine CDX API / news archive ingestion.
   - **Shared Rate Limiting & Cooldown Protection:**
     - Enforces a client-side minimum request spacing of $\ge 6.0$ seconds between consecutive calls to comply with GDELT's CDN burst limiter.
     - Implements progressive exponential backoff on HTTP 429 (`max(15.0, delay) * 1.5`) to avoid extending upstream IP lockout penalties.
     - Handles upstream HTTP 500/502/503/504 and transient connection resets (`Connection: close`, `RemoteProtocolError`, `ConnectTimeout`).
   - **Extracted Article Metadata:** `title`, `url`, `url_mobile`, `seendate_utc`, `domain`, `language`, `source_country`, `social_image_url`, with classification `NEWS_DISCOVERY`.
   - **Licensing & Attribution:** Open Research Access (GDELT Project).
   - **Epistemic Integrity Notice:** Media discovery records represent reported claims (`NEWS_DISCOVERY` / `PUBLIC_NEWS_MEDIA`) and do not constitute independent factual verification of physical damage or municipal culpability. GDELT indexing volume reflects editorial attention, not incident severity. Absence of an article does not prove an incident did not occur.
   - **MongoDB Caching:** Requests are canonicalized and fingerprinted via SHA-256; responses are hashed via SHA-256 and persisted in `evidence_cache` with a 3-day TTL. Identical subsequent requests are served in sub-millisecond time.
4. **OSM Overpass Infrastructure Specifications (Official Reference):**
   - **Supported Infrastructure Categories:** `ROADS`, `BRIDGES`, `CULVERTS`, `DRAINAGE`, `WATERWAYS`, `EMERGENCY_SERVICES`.
   - **Bounding Box Convention:** Strictly `south, west, north, east` with max area limit of 0.25 sq degrees (~55 km × 55 km).
   - **Query Execution:** Safe server-side Overpass QL generation with `out geom meta;` preserving geometry (Point, LineString) in `[longitude, latitude]` order, OSM element IDs, version, and tags.
   - **Mirror Rotation Pool:** `https://overpass-api.de/api/interpreter`, `https://lz4.overpass-api.de/api/interpreter`, `https://overpass.kumi.systems/api/interpreter` with bounded failover.
   - **Licensing & Attribution:** Licensed under Open Data Commons Open Database License (ODbL); attribution: `© OpenStreetMap contributors`.
   - **Epistemic Integrity Notice:** Features represent mapped baseline infrastructure (`MAPPED_INFRASTRUCTURE`), not verified physical damage. Bridge or road tags do not verify structural integrity or operational status; absence in OSM does not prove absence in reality.
5. **OpenAQ Dynamic Attribution:** Each ingested air quality reading must save the exact `provider.license` string from the API payload.
6. **Internet Archive Wayback CDX API Specifications (Official Reference):**
   - **Endpoint:** `https://web.archive.org/cdx/search/cdx`
   - **Supported Query Capabilities:** Exact, prefix, host, and domain matching (`matchType`), flexible boundary timestamps (1 to 14 digits), CDX filters (`filter`), collapsing (`collapse`), limit (1 to 500), and dynamic field selection (`fl`).
   - **SSRF & Security Isolation:**
     - Direct requests to user-supplied target domains are strictly forbidden. Only the official HTTPS CDX endpoint is contacted.
     - Rejects IPv4 and IPv6 loopback (`127.0.0.1`, `::1`), private ranges (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`), link-local/cloud metadata (`169.254.169.254`), reserved, multicast, unspecified, and IPv4-mapped IPv6 literals (`::ffff:...`).
     - Blocks credential-bearing URLs (`user:pass@host`), non-numeric or invalid ports, and unsupported protocol schemes (only HTTP/HTTPS allowed).
     - Normalizes Internationalized Domain Names (IDN) using IDNA ASCII Punycode and strips trailing DNS root dots.
   - **Dynamic Parsing & Calendar Timestamp Validation:**
     - Dynamically detects and maps JSON column positions by header name without assuming fixed column ordering.
     - Strict calendar validity enforcement: capture timestamps must be exactly 14 digits (`YYYYMMDDhhmmss`) representing a valid calendar datetime in UTC. Malformed or impossible dates (e.g. Feb 31) are rejected without padding.
     - Preserves raw WARC metadata: `original_url`, `timestamp`, `capture_time_utc`, `mimetype`, `origin_statuscode`, `digest`, `length`, `snapshot_url`, and `raw_snapshot_url` (with `id_` flag).
     - Generates deterministic capture evidence IDs (`cdx-{sha256[:16]}`) across repeated queries.
   - **Application Rate Limiting:** Conservative per-process spacing policy of $\ge 1.5$ seconds between consecutive calls to `web.archive.org`, with dynamic HTTP 429/503 `Retry-After` backoff.
   - **Caching:** Search index cache persisted in MongoDB `evidence_cache` with a 24-hour TTL, preserving SHA-256 content hashes, original retrieval timestamps, and deterministic capture evidence IDs.
   - **Licensing & Rights Separation:**
     - Archive infrastructure: `Data from the Internet Archive Wayback Machine (https://web.archive.org/)`.
     - Publisher rights: Preserving web captures does not convey or transfer copyright in third-party content. Copyright remains exclusively with original publishers.
   - **Core Epistemic Standard:** Historical webpage captures prove what content was retrievable at the recorded capture timestamp; they do NOT prove that the assertions within that webpage are factually accurate.
7. **Internet Archive Wayback Snapshot Content Extraction Specifications (Phase 2, Step 6, Task 2):**
   - **Raw Snapshot Endpoint:** `https://web.archive.org/web/{timestamp}id_/{original_url}`
   - **Replay Bypass:** Content is retrieved strictly via the raw `id_` URL flag to strip Wayback navigation chrome, dynamic toolbars, and injected analytics scripts.
   - **Security & Domain Isolation:**
     - Outbound requests are strictly restricted to `web.archive.org`. Direct outbound requests to original publisher domains are strictly prohibited.
     - Automatic redirect following is disabled (`follow_redirects=False`).
     - Manual redirect validation loop: every redirect is manually checked. Target destination must match `web.archive.org` exactly.
     - Maximum 3 redirect hops.
     - Rejects non-standard ports (allowed only 80, 443, or default), credential-bearing URLs (`user:pass`), disallowed schemes, and private IP/SSRF targets.
   - **Streaming & Bounded Size Limits:**
     - HTML maximum payload limit: 5 MB (`5,242,880` bytes).
     - PDF maximum payload limit: 15 MB (`15,728,640` bytes).
     - Downloads are streamed in bounded chunks of 64 KB (`65,536` bytes).
     - Upfront check of `Content-Length` header terminates connection immediately if declared size exceeds limits (`PAYLOAD_TOO_LARGE`).
     - Cumulative byte counter enforces size limits during streaming to prevent memory exhaustion from omitted or inaccurate `Content-Length` headers.
   - **Content Validation & Magic Bytes:**
     - PDF validation: payload must begin with `%PDF-` magic bytes header (`content_bytes.startswith(b"%PDF-")`). Mismatched or masquerading payloads are rejected with `UNSUPPORTED_MIME`.
     - HTML validation: initial 1024 bytes must contain zero null bytes (`b"\x00"`). Binary payloads masquerading as HTML are rejected with `UNSUPPORTED_MIME`.
   - **Bounded Text Extraction:**
     - HTML: parsed with BeautifulSoup (`html.parser`). Non-content elements (`script`, `style`, `noscript`, `svg`, `nav`, `header`, `footer`, `form`, `iframe`, `aside`) are decomposed. Page `<title>` is extracted. Text is cleaned of redundant whitespace and bounded to 50,000 characters (`is_truncated=True` if exceeded).
     - PDF: parsed with PyMuPDF (`pymupdf`). Extracts document title metadata. Processes text page-by-page up to a ceiling of 100 pages and 50,000 characters. Safely detects and reports image-only scans without extractable text layers.
   - **90-Day Evidence Cache:**
     - Responses are persisted in MongoDB `evidence_cache` under key `snapshot|{timestamp}|{original_url}|{digest}` with a 90-day TTL (`7,776,000` seconds).
     - Maintains independent cryptographic identities: downloaded content SHA-256 (`content_sha256`) is distinct from the CDX WARC payload digest (`cdx_digest`).
     - Subsequent identical queries return in sub-10ms with `cache_status="HIT"`.
   - **Epistemic Principles:**
     - Preserving and extracting an archived document proves only that the text was publicly retrievable on the web at that timestamp.
     - It does not verify that claims made within the archived document are factually true or legally established.
     - Intellectual property remains exclusively with original publishers.

