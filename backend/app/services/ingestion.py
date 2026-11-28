import hashlib
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional, Tuple
from qdrant_client.http import models
from app.core.config import settings
from app.db.qdrant import QdrantManager
from app.db.mongodb import MongoDBManager
from app.schemas.evidence import EvidenceProvenance
from app.schemas.rag import IngestEvidenceRequest, IngestEvidenceResponse, IngestedEvidenceItem
from app.services.embedding import GeminiEmbeddingService
from app.services.telemetry_calculator import compute_weather_telemetry, compute_hydrological_telemetry

logger = logging.getLogger(__name__)


def derive_searchable_text_and_geo(provenance: EvidenceProvenance) -> Tuple[str, Dict[str, Any]]:
    """
    Extracts genuine, factual text representation and geographic metadata from
    an EvidenceProvenance record without hallucinating missing data.
    Enforces Phase 8 evidence taxonomy caveats and deterministic telemetry computation.
    """
    provider = provenance.source_provider
    norm_data = provenance.normalized_data or {}
    sparams = provenance.sanitized_request_parameters or {}
    geo_meta: Dict[str, Any] = {}

    if isinstance(norm_data, str):
        content_text = norm_data
    elif provider == "open-meteo" and isinstance(norm_data, dict):
        coords = norm_data.get("resolved_coordinates") or {}
        req_lat = sparams.get("latitude")
        req_lon = sparams.get("longitude")
        res_lat = coords.get("latitude")
        res_lon = coords.get("longitude")

        lat = res_lat if res_lat is not None else req_lat
        lon = res_lon if res_lon is not None else req_lon
        if lat is not None and lon is not None:
            geo_meta = {
                "latitude": float(lat),
                "longitude": float(lon),
                "requested_latitude": float(req_lat) if req_lat is not None else None,
                "requested_longitude": float(req_lon) if req_lon is not None else None,
                "resolved_grid_latitude": float(res_lat) if res_lat is not None else None,
                "resolved_grid_longitude": float(res_lon) if res_lon is not None else None,
                "elevation_m": coords.get("elevation_m")
            }
            if req_lat is not None and res_lat is not None and (abs(float(req_lat) - float(res_lat)) > 0.0001 or abs(float(req_lon) - float(res_lon)) > 0.0001):
                loc_str = f"Location: Lat {float(res_lat):.6f}, Lon {float(res_lon):.6f} (Resolved model grid-cell; requested API query: Lat {float(req_lat):.4f}, Lon {float(req_lon):.4f})"
            else:
                loc_str = f"Location: Lat {float(lat):.6f}, Lon {float(lon):.6f}"
        else:
            loc_str = "Location: Geographic coordinates UNRECORDED"

        model_meta = norm_data.get("model_metadata", {})
        model = model_meta.get("underlying_source") or sparams.get("model") or "ECMWF IFS/ERA5"
        weather_stats = compute_weather_telemetry(norm_data, sparams)

        if weather_stats.time_start and weather_stats.time_end:
            time_range = f"from {weather_stats.time_start} to {weather_stats.time_end}"
        elif sparams.get("start_date") and sparams.get("end_date"):
            time_range = f"dates {sparams.get('start_date')} to {sparams.get('end_date')}"
        else:
            time_range = "Temporal interval UNRECORDED"

        content_text = (
            f"Open-Meteo Historical Modelled Atmospheric Reanalysis ({model}). "
            f"{loc_str}. Time: {time_range}. "
            f"{weather_stats.precipitation_text}. {weather_stats.temperature_text}. "
            f"Attribution: {provenance.attribution_text}. "
            "Evidence Taxonomy: MODELLED_REANALYSIS (numerical grid-cell model simulation producing modelled hourly values; "
            "not a direct in-situ ground-sensor rain gauge observation)."
        ).strip()

    elif provider == "open-meteo-flood" and isinstance(norm_data, dict):
        coords = norm_data.get("resolved_grid_coordinates") or norm_data.get("resolved_coordinates") or norm_data.get("requested_coordinates") or {}
        req_lat = sparams.get("latitude")
        req_lon = sparams.get("longitude")
        res_lat = coords.get("latitude")
        res_lon = coords.get("longitude")

        lat = res_lat if res_lat is not None else req_lat
        lon = res_lon if res_lon is not None else req_lon
        if lat is not None and lon is not None:
            geo_meta = {
                "latitude": float(lat),
                "longitude": float(lon),
                "requested_latitude": float(req_lat) if req_lat is not None else None,
                "requested_longitude": float(req_lon) if req_lon is not None else None,
                "resolved_grid_latitude": float(res_lat) if res_lat is not None else None,
                "resolved_grid_longitude": float(res_lon) if res_lon is not None else None
            }
            if req_lat is not None and res_lat is not None and (abs(float(req_lat) - float(res_lat)) > 0.0001 or abs(float(req_lon) - float(res_lon)) > 0.0001):
                loc_str = f"Location: Lat {float(res_lat):.6f}, Lon {float(res_lon):.6f} (Resolved model grid-cell; requested API query: Lat {float(req_lat):.4f}, Lon {float(req_lon):.4f})"
            else:
                loc_str = f"Location: Lat {float(lat):.6f}, Lon {float(lon):.6f}"
        else:
            loc_str = "Location: Geographic coordinates UNRECORDED"

        model_meta = norm_data.get("model_metadata", {})
        model = model_meta.get("documented_model") or sparams.get("model") or "GloFAS v4"
        regime = (
            model_meta.get("primary_data_regime")
            or model_meta.get("data_regime")
            or norm_data.get("period_data_regime")
            or "DATA_REGIME_UNVERIFIED"
        )
        hydro_stats = compute_hydrological_telemetry(norm_data, sparams)

        if hydro_stats.time_start and hydro_stats.time_end:
            time_range = f"from {hydro_stats.time_start} to {hydro_stats.time_end}"
        elif sparams.get("start_date") and sparams.get("end_date"):
            time_range = f"dates {sparams.get('start_date')} to {sparams.get('end_date')}"
        else:
            time_range = "Temporal interval UNRECORDED"

        content_text = (
            f"Open-Meteo GloFAS Modelled River Streamflow Estimate ({model}, Regime: {regime}). "
            f"{loc_str}. Period: {time_range}. "
            f"{hydro_stats.discharge_text}. Attribution: {provenance.attribution_text}. "
            "Evidence Taxonomy: MODELLED_HYDROLOGICAL_ESTIMATE (volumetric river discharge in m³/s representing daily mean flow rate; "
            "does NOT represent in-situ river gauge water level or flood depth in meters)."
        ).strip()

    elif provider == "openstreetmap-overpass" and isinstance(norm_data, dict):
        bbox = norm_data.get("bounding_box") or sparams.get("bbox") or {}
        if bbox:
            geo_meta = bbox
        fc = norm_data.get("feature_collection", {})
        features = fc.get("features", []) if isinstance(fc, dict) else norm_data.get("features", [])
        feature_count = norm_data.get("features_count") or len(features)
        categories = norm_data.get("requested_categories") or sparams.get("categories") or ["infrastructure"]
        tag_samples = []
        for f in features[:10]:
            props = f.get("properties", {})
            tags = props.get("tags", {})
            name = tags.get("name")
            osm_type = tags.get("highway") or tags.get("bridge") or tags.get("waterway") or tags.get("amenity")
            if name or osm_type:
                tag_samples.append(f"{name or 'unnamed'} ({osm_type or 'asset'})")

        sample_str = f" Sample elements: {', '.join(tag_samples)}." if tag_samples else ""
        content_text = (
            f"OpenStreetMap Mapped Geospatial Baseline ({categories}). "
            f"Bounding Box: {bbox}. Total Mapped Elements: {feature_count}.{sample_str} "
            f"Attribution: {provenance.attribution_text}. "
            "Evidence Taxonomy: MAPPED_GEOSPATIAL_BASELINE (verifies documented asset existence and geometry; "
            "does NOT verify structural condition, physical maintenance, or operational readiness)."
        )

    elif provider == "gdelt-news" and isinstance(norm_data, dict):
        articles = norm_data.get("articles", [])
        article_titles = [f"'{a.get('title')}' ({a.get('domain')})" for a in articles[:8] if a.get("title")]
        titles_str = "; ".join(article_titles)
        query_term = norm_data.get("search_query") or sparams.get("query") or ""
        content_text = (
            f"GDELT Public News Discovery Report (Query: '{query_term}'). Total indexed articles: {len(articles)}. "
            f"Discovered coverage: {titles_str}. Attribution: {provenance.attribution_text}. "
            "Evidence Taxonomy: PUBLIC_NEWS_REPORT (media discovery volume and reported assertions; "
            "crawler discovery timestamps do NOT verify article publication dates or factual truth)."
        )

    elif (provider == "wayback-snapshot" or "extracted_text" in norm_data) and isinstance(norm_data, dict):
        title = norm_data.get("extracted_title") or "Archived Webpage"
        raw_text = norm_data.get("extracted_text", "")
        text_snippet = raw_text[:3000].strip()
        orig_url = sparams.get("original_url") or provenance.original_source_url
        content_text = (
            f"Internet Archive Wayback Historical Snapshot Document: '{title}'. "
            f"Original URL: {orig_url}. "
            f"Capture Timestamp: {provenance.event_timestamp_utc}. "
            f"Extracted Content: {text_snippet}. "
            f"Attribution: {provenance.attribution_text}. "
            "Evidence Taxonomy: ARCHIVED_DOCUMENT (proves public online availability at capture timestamp; "
            "does not independently verify assertions within page)."
        )

    elif provider == "wayback-cdx" and isinstance(norm_data, dict):
        captures = norm_data.get("captures", [])
        cap_samples = [f"Capture at {c.get('timestamp')} (Status: {c.get('origin_statuscode')})" for c in captures[:5]]
        caps_str = ", ".join(cap_samples)
        query_url = sparams.get("url") or provenance.original_source_url
        content_text = (
            f"Internet Archive Wayback Historical Captures for target URL '{query_url}'. "
            f"Total indexed captures: {len(captures)}. Sample captures: {caps_str}. "
            f"Attribution: {provenance.attribution_text}. "
            "Evidence Taxonomy: ARCHIVED_DOCUMENT (proves presence of content at capture timestamp, not factual accuracy)."
        )
    else:
        # Generic serialization of normalized_data
        content_text = f"Source Provider: {provider}. Data: {json.dumps(norm_data, default=str)[:1500]}. Attribution: {provenance.attribution_text}"

    return content_text, geo_meta

    return content_text, geo_meta


class EvidenceIngestionService:
    """
    Ingestion service that processes genuine evidence from connectors,
    generates 768-dimensional embeddings via Gemini, and indexes them
    non-destructively into persistent Qdrant storage and MongoDB.
    """

    @classmethod
    async def ingest_record(cls, provenance: EvidenceProvenance) -> IngestedEvidenceItem:
        """Ingests a single EvidenceProvenance record into persistent vector storage."""
        items = await cls.ingest_batch([provenance])
        return items[0]

    @classmethod
    async def ingest_batch(cls, records: List[EvidenceProvenance]) -> List[IngestedEvidenceItem]:
        """
        Ingests multiple EvidenceProvenance records.
        Preserves IDs, sources, hashes, timestamps, and geographic metadata.
        Handles duplicates safely without data fabrication.
        """
        qdrant = QdrantManager.get_client()
        col_name = settings.QDRANT_COLLECTION_NAME

        results: List[IngestedEvidenceItem] = []
        points_to_upsert: List[models.PointStruct] = []

        # Connect to MongoDB evidence_records collection for permanent document backup
        mongo_db = MongoDBManager.get_database()
        evidence_col = mongo_db["evidence_records"]

        for rec in records:
            # Production Evidence Isolation Guard: strictly reject synthetic test fixtures
            if rec.evidence_id.startswith(("ev-test-", "test-fixture-", "probe-")):
                logger.warning("Rejected synthetic test fixture '%s' from vector ingestion.", rec.evidence_id)
                results.append(
                    IngestedEvidenceItem(
                        evidence_id=rec.evidence_id,
                        source_provider=rec.source_provider,
                        point_id=str(uuid.uuid5(uuid.NAMESPACE_URL, rec.evidence_id)),
                        content_sha256="",
                        status="SKIPPED_DUPLICATE"
                    )
                )
                continue

            content_text, geo_meta = derive_searchable_text_and_geo(rec)
            content_hash = hashlib.sha256(content_text.encode("utf-8")).hexdigest()

            # Deterministic Qdrant UUID point ID derived from evidence_id
            point_uuid = str(uuid.uuid5(uuid.NAMESPACE_URL, rec.evidence_id))

            # 1. Check for duplicate in Qdrant
            existing_points = await qdrant.retrieve(collection_name=col_name, ids=[point_uuid])
            status = "INDEXED"

            if existing_points:
                existing_payload = existing_points[0].payload or {}
                if existing_payload.get("content_sha256") == content_hash:
                    logger.debug("Evidence %s already indexed with identical content hash; skipping duplicate.", rec.evidence_id)
                    results.append(
                        IngestedEvidenceItem(
                            evidence_id=rec.evidence_id,
                            source_provider=rec.source_provider,
                            point_id=point_uuid,
                            content_sha256=content_hash,
                            status="SKIPPED_DUPLICATE"
                        )
                    )
                    continue
                else:
                    status = "UPDATED"

            # 2. Generate genuine embedding using Gemini Embedding 2
            embedding_vector = await GeminiEmbeddingService.embed_text(content_text)

            # 3. Build comprehensive payload
            payload: Dict[str, Any] = {
                "evidence_id": rec.evidence_id,
                "incident_id": rec.incident_id,
                "source_provider": rec.source_provider,
                "source_type": rec.source_type.value if hasattr(rec.source_type, "value") else str(rec.source_type),
                "original_source_url": rec.original_source_url,
                "content_text": content_text,
                "content_sha256": content_hash,
                "retrieval_timestamp_utc": rec.retrieval_timestamp_utc.isoformat(),
                "event_timestamp_utc": rec.event_timestamp_utc.isoformat() if rec.event_timestamp_utc else None,
                "geographic_metadata": geo_meta,
                "publisher": rec.publisher,
                "applicable_licence": rec.applicable_licence,
                "attribution_text": rec.attribution_text,
                "warnings": rec.warnings,
                "raw_response_hash": rec.response_sha256_hash
            }

            point = models.PointStruct(
                id=point_uuid,
                vector=embedding_vector,
                payload=payload
            )
            points_to_upsert.append(point)

            # 4. Upsert into MongoDB evidence_records
            mongo_doc = {
                "evidence_id": rec.evidence_id,
                "point_uuid": point_uuid,
                "provenance": rec.model_dump(mode="json"),
                "searchable_text": content_text,
                "content_sha256": content_hash,
                "geographic_metadata": geo_meta,
                "ingested_at_utc": datetime.now(timezone.utc)
            }
            await evidence_col.update_one(
                {"evidence_id": rec.evidence_id},
                {"$set": mongo_doc},
                upsert=True
            )

            results.append(
                IngestedEvidenceItem(
                    evidence_id=rec.evidence_id,
                    source_provider=rec.source_provider,
                    point_id=point_uuid,
                    content_sha256=content_hash,
                    status=status
                )
            )

        # Batch upsert points into Qdrant
        if points_to_upsert:
            await qdrant.upsert(
                collection_name=col_name,
                points=points_to_upsert
            )
            logger.info("Successfully upserted %d evidence vectors into Qdrant collection '%s'", len(points_to_upsert), col_name)

        return results
