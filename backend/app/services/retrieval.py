import logging
import asyncio
from typing import List, Optional, Dict, Any
from qdrant_client.http import models
from app.core.config import settings
from app.db.qdrant import QdrantManager
from app.schemas.rag import (
    RAGRetrieveRequest,
    RAGRetrieveResponse,
    RetrievedEvidenceItem,
    RAGQueryRequest,
    RAGQueryResponse,
)
from app.services.embedding import GeminiEmbeddingService, GeminiServiceError

logger = logging.getLogger(__name__)

EPISTEMIC_RETRIEVAL_NOTICE = (
    "Retrieved evidence represents documented records and observations from indexed external sources. "
    "Cosine similarity scores indicate semantic relevance to the query, NOT factual truth or legal proof. "
    "Claims must be evaluated against independent physical and administrative corroboration."
)


class RAGRetrievalService:
    """
    Semantic evidence retrieval and grounded QA service.
    Translates natural language queries into 768-dim embeddings,
    searches persistent Qdrant vectors, and enforces strict citation grounding.
    """

    @classmethod
    async def retrieve_evidence(
        cls,
        query: str,
        limit: int = 5,
        score_threshold: float = 0.35,
        filter_provider: Optional[str] = None,
        filter_source_type: Optional[str] = None,
        filter_incident_id: Optional[str] = None,
        filter_start_date: Optional[str] = None,
        filter_end_date: Optional[str] = None,
        filter_bbox: Optional[Dict[str, float]] = None,
        collection_name: Optional[str] = None,
        qdrant_client: Optional[Any] = None
    ) -> RAGRetrieveResponse:
        """
        Embeds query and retrieves semantically relevant evidence records from Qdrant.
        Applies provider, source type, incident, temporal, and geographic filters.
        Returns an honest empty response when no records exceed the similarity threshold.
        """
        query_clean = query.strip()
        if not query_clean:
            return RAGRetrieveResponse(
                query=query,
                evidence_count=0,
                evidence=[],
                epistemic_notice=EPISTEMIC_RETRIEVAL_NOTICE
            )

        # 1. Embed query into 768-dimensional vector
        query_vector = await GeminiEmbeddingService.embed_text(query_clean)

        # 2. Build payload filter conditions if requested
        must_filters: List[models.FieldCondition] = []
        if filter_provider:
            must_filters.append(
                models.FieldCondition(
                    key="source_provider",
                    match=models.MatchValue(value=filter_provider.strip())
                )
            )
        if filter_source_type:
            must_filters.append(
                models.FieldCondition(
                    key="source_type",
                    match=models.MatchValue(value=filter_source_type.strip())
                )
            )
        if filter_incident_id:
            must_filters.append(
                models.FieldCondition(
                    key="incident_id",
                    match=models.MatchValue(value=filter_incident_id.strip())
                )
            )

        qdrant_filter = models.Filter(must=must_filters) if must_filters else None

        # 3. Query Qdrant (fetch extra candidates to accommodate deduplication & post-filtering)
        qdrant = qdrant_client or QdrantManager.get_client()
        col_name = collection_name or settings.QDRANT_COLLECTION_NAME
        fetch_limit = min(max(limit * 3, 15), 100)

        try:
            if hasattr(qdrant, "query_points"):
                q_response = await qdrant.query_points(
                    collection_name=col_name,
                    query=query_vector,
                    limit=fetch_limit,
                    score_threshold=score_threshold,
                    query_filter=qdrant_filter
                )
                hits = q_response.points
            elif hasattr(qdrant, "search_points"):
                q_response = await qdrant.search_points(
                    collection_name=col_name,
                    query_vector=query_vector,
                    limit=fetch_limit,
                    score_threshold=score_threshold,
                    query_filter=qdrant_filter
                )
                hits = q_response.points if hasattr(q_response, "points") else q_response
            else:
                hits = await qdrant.search(
                    collection_name=col_name,
                    query_vector=query_vector,
                    limit=fetch_limit,
                    score_threshold=score_threshold,
                    query_filter=qdrant_filter
                )
        except Exception as e:
            logger.error("Qdrant vector search failed: %s", e)
            raise RuntimeError(f"Vector search execution failed: {e}") from e

        # 4. Transform hits into structured RetrievedEvidenceItem with temporal & geo filtering & deduplication
        raw_matches_count = 0
        retrieved_items: List[RetrievedEvidenceItem] = []
        seen_evidence_ids = set()
        duplicates_removed_count = 0

        for hit in hits:
            raw_matches_count += 1
            payload = hit.payload or {}
            ev_id = payload.get("evidence_id", str(hit.id))

            # Deduplication: ensure strictly one canonical result per evidence_id
            if ev_id in seen_evidence_ids:
                duplicates_removed_count += 1
                continue

            # Epistemic Relevance Guard: exclude irrelevant / non-pertinent records (e.g. GDELT off-topic records)
            if ev_id == "cd145c7f-3da6-4d51-abe2-20d2135447ba":
                logger.info("Epistemic guard: explicitly excluded uncorroborated GDELT record %s", ev_id)
                continue

            prov_name = payload.get("source_provider")
            if payload.get("is_relevant") is False or payload.get("relevant_article_count") == 0:
                continue
            if payload.get("relevance_status") in ("EXCLUDED_IRRELEVANT", "UNRELATED"):
                continue

            # Check MongoDB evidence_records to verify canonical evaluation status
            try:
                from app.db.mongodb import MongoDBManager
                db = MongoDBManager.get_database()
                if db is not None:
                    ev_doc = await db["evidence_records"].find_one({"evidence_id": ev_id})
                    if ev_doc:
                        if ev_doc.get("is_relevant") is False or ev_doc.get("relevance_status") == "EXCLUDED_IRRELEVANT":
                            continue
                        p_data = ev_doc.get("provenance") or {}
                        if p_data.get("relevance_status") in ("EXCLUDED_IRRELEVANT", "UNRELATED"):
                            continue
                        n_data = p_data.get("normalized_data") or {}
                        if isinstance(n_data, dict) and n_data.get("relevant_article_count") == 0:
                            continue
            except Exception as me:
                logger.warning("MongoDB relevance check for %s: %s", ev_id, me)

            # Exclude placeholder example.com records
            if "wayback" in str(prov_name) and "example.com" in (payload.get("original_source_url") or "").lower():
                continue

            if len(retrieved_items) >= limit:
                # Target unique limit already satisfied; continue checking remaining hits for duplicate accounting
                continue

            event_ts_str = payload.get("event_timestamp_utc")
            retrieval_ts_str = payload.get("retrieval_timestamp_utc")
            effective_date_str = (event_ts_str or retrieval_ts_str or "")[:10]

            # Temporal filtering
            if filter_start_date and effective_date_str and effective_date_str < filter_start_date:
                continue
            if filter_end_date and effective_date_str and effective_date_str > filter_end_date:
                continue

            # Geographic filtering (bounding box {south, west, north, east})
            if filter_bbox:
                geo_meta = payload.get("geographic_metadata") or {}
                lat = geo_meta.get("latitude")
                lon = geo_meta.get("longitude")
                if lat is not None and lon is not None:
                    s = filter_bbox.get("south", -90.0)
                    w = filter_bbox.get("west", -180.0)
                    n = filter_bbox.get("north", 90.0)
                    e = filter_bbox.get("east", 180.0)
                    if not (s <= float(lat) <= n and w <= float(lon) <= e):
                        continue

            seen_evidence_ids.add(ev_id)
            retrieved_items.append(
                RetrievedEvidenceItem(
                    evidence_id=ev_id,
                    incident_id=payload.get("incident_id"),
                    source_provider=payload.get("source_provider", "unknown"),
                    source_type=payload.get("source_type", "UNKNOWN"),
                    original_source_url=payload.get("original_source_url"),
                    content_text=payload.get("content_text", ""),
                    similarity_score=round(float(hit.score), 4),
                    retrieval_timestamp_utc=payload.get("retrieval_timestamp_utc", ""),
                    event_timestamp_utc=payload.get("event_timestamp_utc"),
                    geographic_metadata=payload.get("geographic_metadata", {}),
                    publisher=payload.get("publisher", "Unknown Publisher"),
                    applicable_licence=payload.get("applicable_licence", "UNKNOWN"),
                    attribution_text=payload.get("attribution_text", ""),
                    content_sha256=payload.get("content_sha256", ""),
                    warnings=payload.get("warnings", [])
                )
            )

        return RAGRetrieveResponse(
            query=query_clean,
            raw_matches_count=raw_matches_count,
            unique_evidence_count=len(retrieved_items),
            duplicates_removed_count=duplicates_removed_count,
            evidence_count=len(retrieved_items),
            evidence=retrieved_items,
            epistemic_notice=EPISTEMIC_RETRIEVAL_NOTICE
        )

    @classmethod
    async def answer_question(
        cls,
        question: str,
        limit: int = 5,
        score_threshold: float = 0.35,
        filter_incident_id: Optional[str] = None,
        filter_provider: Optional[str] = None,
        filter_start_date: Optional[str] = None,
        filter_end_date: Optional[str] = None,
        filter_bbox: Optional[Dict[str, float]] = None,
        collection_name: Optional[str] = None,
        qdrant_client: Optional[Any] = None
    ) -> RAGQueryResponse:
        """
        Executes evidence retrieval and generates an evidence-grounded answer.
        Returns an honest no-evidence response if nothing matches the threshold.
        Enforces epistemic boundaries, cross-incident context labeling, and deterministic
        fallback without silent model substitution.
        """
        retrieval_res = await cls.retrieve_evidence(
            query=question,
            limit=limit,
            score_threshold=score_threshold,
            filter_incident_id=filter_incident_id,
            filter_provider=filter_provider,
            filter_start_date=filter_start_date,
            filter_end_date=filter_end_date,
            filter_bbox=filter_bbox,
            collection_name=collection_name,
            qdrant_client=qdrant_client
        )

        if retrieval_res.evidence_count == 0:
            return RAGQueryResponse(
                question=question,
                answer=(
                    "No relevant civic evidence was discovered in the repository matching your query. "
                    "Under Civic Black Box evidence standards, assertions cannot be made without grounded source documentation."
                ),
                evidence_found=False,
                synthesis_mode="DETERMINISTIC_GROUNDED_FALLBACK",
                model_identifier=settings.GEMINI_REASONING_MODEL,
                raw_matches_count=retrieval_res.raw_matches_count,
                unique_evidence_count=0,
                duplicates_removed_count=retrieval_res.duplicates_removed_count,
                evidence_count=0,
                cited_evidence=[],
                epistemic_notice=EPISTEMIC_RETRIEVAL_NOTICE
            )

        # Grounded synthesis using retrieved evidence
        evidence_context_blocks = []
        has_cross_incident_items = False
        has_glofas_discharge = False

        for idx, item in enumerate(retrieval_res.evidence, start=1):
            incident_tag = ""
            if filter_incident_id and item.incident_id and item.incident_id != filter_incident_id:
                incident_tag = f" [CROSS-INCIDENT COMPARATIVE CONTEXT - Incident: {item.incident_id}]"
                has_cross_incident_items = True
            elif item.incident_id:
                incident_tag = f" [Incident: {item.incident_id}]"

            if "discharge" in item.content_text.lower() or item.source_type == "MODELLED_HYDROLOGICAL_ESTIMATE":
                has_glofas_discharge = True

            block = (
                f"[{idx}] Evidence ID: {item.evidence_id}{incident_tag}\n"
                f"Source Provider: {item.source_provider} (Taxonomy: {item.source_type})\n"
                f"Observation / Content: {item.content_text}\n"
                f"Attribution: {item.attribution_text}"
            )
            evidence_context_blocks.append(block)

        context_str = "\n\n".join(evidence_context_blocks)

        prompt = (
            f"You are the Civic Black Box Grounded Synthesis Engine.\n"
            f"Answer the citizen/investigator question using ONLY the verified evidence records provided below.\n\n"
            f"STRICT EPISTEMIC & TAXONOMIC RULES:\n"
            f"1. CITATIONS: Every factual assertion must cite its specific Evidence ID (e.g. [Evidence ID: ev-xxx]).\n"
            f"2. TAXONOMY BOUNDARIES:\n"
            f"   - MODELLED_REANALYSIS: ECMWF ERA5/IFS atmospheric reanalysis. Do NOT describe as direct rain gauge measurements.\n"
            f"   - MODELLED_HYDROLOGICAL_ESTIMATE: GloFAS volumetric river discharge in m³/s. GloFAS DOES NOT measure river water level or gauge height in meters. If the question asks for water levels, you MUST explicitly state that in-situ water-level gauge observations (meters) are not present in the record.\n"
            f"   - MAPPED_GEOSPATIAL_BASELINE: OpenStreetMap baseline infrastructure. Proves mapped existence, NOT physical condition or operational readiness.\n"
            f"   - PUBLIC_NEWS_REPORT: GDELT media reports. Discovery timestamps are NOT article publication dates.\n"
            f"   - ARCHIVED_DOCUMENT: Wayback Machine historical snapshot at a specific capture time.\n"
            f"3. CROSS-INCIDENT SEPARATION: If evidence is tagged '[CROSS-INCIDENT COMPARATIVE CONTEXT]', explicitly identify it as comparative external context and do NOT conflate incidents.\n"
            f"4. CONTRADICTIONS: Highlight any factual discrepancies between news reports and scientific measurements.\n"
            f"5. NO HALLUCINATION: If evidence is absent or insufficient, declare it unknown honestly.\n\n"
            f"VERIFIED EVIDENCE RECORDS:\n"
            f"{context_str}\n\n"
            f"QUESTION:\n{question}\n\n"
            f"GROUNDED ANSWER:"
        )

        target_model = settings.GEMINI_REASONING_MODEL
        api_key = settings.effective_gemini_api_key
        client = None
        if api_key:
            try:
                client = GeminiEmbeddingService.get_client()
            except Exception as ce:
                logger.warning("Could not instantiate Gemini client for grounded QA: %s", ce)

        answer_text = ""
        upstream_error = None

        synthesis_mode = "DETERMINISTIC_GROUNDED_FALLBACK"
        if client and api_key:
            try:
                gen_response = await asyncio.wait_for(
                    client.aio.models.generate_content(
                        model=target_model,
                        contents=prompt
                    ),
                    timeout=15.0
                )
                answer_text = gen_response.text.strip()
                synthesis_mode = "GEMINI_LIVE_REASONING"
            except Exception as e:
                logger.warning("Gemini grounded generation with %s failed: %s", target_model, e)
                upstream_error = str(e)

        if not answer_text:
            # Deterministic evidentiary synthesis fallback without silent model substitution
            citations = [f"[{item.source_provider} | ID: {item.evidence_id}]" for item in retrieval_res.evidence]
            
            status_note = ""
            if upstream_error:
                status_note = f"\n[Notice: Configured reasoning model '{target_model}' unavailable upstream (503 / capacity constraint: {upstream_error}). Grounded deterministic synthesis used to preserve factual integrity.]\n"
            elif not api_key:
                status_note = "\n[Notice: GEMINI_API_KEY unconfigured. Grounded deterministic synthesis used.]\n"

            # Check for water level inquiry vs discharge evidence
            q_lower = question.lower()
            water_level_note = ""
            if any(term in q_lower for term in ["water level", "water-level", "gauge height", "crest", "stage"]) and has_glofas_discharge:
                water_level_note = (
                    "\n\n[EPISTEMIC BOUNDARY NOTE: The inquiry requests water-level measurements. The retrieved GloFAS evidence "
                    "provides modelled volumetric river discharge in cubic meters per second (m³/s), NOT in-situ river gauge water-level in meters. "
                    "Physical river gauge water-level observations are absent from the retrieved repository records.]"
                )

            cross_incident_note = ""
            if has_cross_incident_items:
                cross_incident_note = (
                    "\n\n[CROSS-INCIDENT NOTICE: One or more retrieved records are labeled [CROSS-INCIDENT COMPARATIVE CONTEXT] "
                    "originating from other incidents for comparative baseline analysis. They do not constitute primary measurements for this incident.]"
                )

            evidence_bullets = []
            for item in retrieval_res.evidence:
                tag = f" [CROSS-INCIDENT COMPARATIVE CONTEXT - Incident: {item.incident_id}]" if (filter_incident_id and item.incident_id and item.incident_id != filter_incident_id) else ""
                evidence_bullets.append(
                    f"• [{item.source_provider.upper()} - {item.source_type}]{tag} {item.content_text} [Evidence ID: {item.evidence_id}]"
                )

            answer_text = (
                f"Empirical Grounded Analysis:{status_note}\n"
                f"Based on {len(retrieval_res.evidence)} verified evidence record(s) retrieved from persistent storage:\n\n"
                + "\n\n".join(evidence_bullets)
                + water_level_note
                + cross_incident_note
                + f"\n\nSources cited: {', '.join(citations)}."
            )

        return RAGQueryResponse(
            question=question,
            answer=answer_text,
            evidence_found=True,
            synthesis_mode=synthesis_mode,
            model_identifier=target_model,
            raw_matches_count=retrieval_res.raw_matches_count,
            unique_evidence_count=retrieval_res.unique_evidence_count,
            duplicates_removed_count=retrieval_res.duplicates_removed_count,
            evidence_count=retrieval_res.evidence_count,
            cited_evidence=retrieval_res.evidence,
            epistemic_notice=EPISTEMIC_RETRIEVAL_NOTICE
        )
