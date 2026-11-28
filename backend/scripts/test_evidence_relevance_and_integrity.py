"""
CIVIC BLACK BOX — PHASE 9.2 REGRESSION SUITE
Verification of Evidence Relevance, Taxonomy Integrity, and Dossier Grounding:
1. Unrelated Bihar news excluded from Delhi Yamuna investigation.
2. Ganga / Patna flooding not treated as Yamuna corroboration.
3. Example.com archive excluded from production investigations and timelines.
4. Data regime uncertainty preserved (DATA_REGIME_UNVERIFIED for post-July 2022 GloFAS).
5. Duplicate / syndicated news sources not counted as independent corroboration.
6. Zero conflicts not falsely interpreted as confirmed consistency (insufficient evidence caveat).
7. Retrieval / crawler timestamps excluded from incident event chronology.
8. OSM truncation disclosed (at least 30 elements, category breakdown, drainage disclaimer).
9. Citation hashes reconcile with evidence cards (no N/A hashes).
10. Cached provider states correctly audited and displayed (LIVE_SUCCESS, CACHE_HIT, FALLBACK_CACHE, NOT_SELECTED).
"""

import asyncio
import os
import sys
import unittest
from datetime import datetime, timezone

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.services.evidence_relevance import EpistemicRelevanceEvaluator, ArticleRelevanceStatus
from app.schemas.incident import SourceType, EpistemicClaimStatus, IncidentCategory
from app.schemas.investigation import (
    ClaimType,
    ConnectorOutcome,
    InvestigationPlan,
    TimelineEvent,
    GeographicFinding,
    InvestigationReport
)
from app.schemas.evidence import EvidenceProvenance
from app.services.claim_analysis import ClaimAnalysisService
from app.services.investigation import InvestigationAgent, audit_connector_outcomes


def make_test_provenance(**kwargs) -> EvidenceProvenance:
    defaults = {
        "incident_id": "test-inv-01",
        "source_provider": "test-provider",
        "source_type": SourceType.DIRECT_SENSOR_MEASUREMENT,
        "original_source_url": "https://api.example.org/test",
        "sanitized_request_parameters": {},
        "publisher": "Test Publisher",
        "applicable_licence": "Open License",
        "attribution_text": "Test Attribution",
        "retrieval_timestamp_utc": datetime.now(timezone.utc),
        "http_status": 200,
        "request_fingerprint": "a" * 64,
        "response_sha256_hash": "b" * 64,
        "cache_status": "MISS",
        "normalized_data": {}
    }
    defaults.update(kwargs)
    return EvidenceProvenance(**defaults)


class TestEvidenceRelevanceAndIntegrity(unittest.TestCase):

    def setUp(self):
        self.agent = InvestigationAgent()
        self.delhi_plan = InvestigationPlan(
            inquiry="Investigate Delhi Yamuna river water level and flooding during July 2024",
            category=IncidentCategory.NATURAL_DISASTER_FLOODING,
            location_name="Delhi",
            coordinates={"latitude": 28.6139, "longitude": 77.2090},
            bounding_box={"south": 28.61, "west": 77.20, "north": 28.63, "east": 77.23},
            start_date="2024-07-01",
            end_date="2024-07-15",
            selected_tools=["open-meteo", "open-meteo-flood", "openstreetmap-overpass", "gdelt-news", "wayback-cdx"],
            selection_reasoning="Full empirical cross-source verification",
            target_questions=[]
        )

    # -------------------------------------------------------------------------
    # TEST 1: Unrelated Bihar News Excluded from Delhi Investigation
    # -------------------------------------------------------------------------
    def test_01_bihar_news_excluded(self):
        bihar_article = {
            "title": "Tejashwi Yadav demands special package for Bihar flood victims , alleges Centre discrimination | India News",
            "url": "https://timesofindia.indiatimes.com/india/tejashwi-yadav/articleshow/134125432.cms",
            "domain": "timesofindia.indiatimes.com",
            "seendate_raw": "20260912T113000Z"
        }
        res = EpistemicRelevanceEvaluator.evaluate_article(
            article=bihar_article,
            target_location="Delhi",
            target_river_or_system="Yamuna",
            target_start_date="2024-07-01",
            target_end_date="2024-07-15"
        )
        self.assertEqual(res["relevance_status"], ArticleRelevanceStatus.UNRELATED.value)
        self.assertFalse(res["admitted_to_claims"])
        self.assertIn("Bihar", res["relevance_reason"])

    # -------------------------------------------------------------------------
    # TEST 2: Ganga / Patna Flooding Not Treated as Yamuna Corroboration
    # -------------------------------------------------------------------------
    def test_02_ganga_patna_not_yamuna_corroboration(self):
        patna_article = {
            "title": "Ganga rises above highest flood mark in Patna ; several low - lying areas face inundation risk",
            "url": "https://timesofindia.indiatimes.com/india/ganga-rises-patna/articleshow/133789994.cms",
            "domain": "timesofindia.indiatimes.com",
            "seendate_raw": "20260905T063000Z"
        }
        eval_res = EpistemicRelevanceEvaluator.evaluate_article(
            article=patna_article,
            target_location="Delhi",
            target_river_or_system="Yamuna"
        )
        self.assertEqual(eval_res["relevance_status"], ArticleRelevanceStatus.UNRELATED.value)
        self.assertFalse(eval_res["admitted_to_claims"])

        patna_article.update(eval_res)
        gdelt_ev = make_test_provenance(
            source_provider="gdelt-news",
            source_type=SourceType.PUBLIC_NEWS_REPORT,
            normalized_data={"articles": [patna_article], "relevant_article_count": 0}
        )
        claims = ClaimAnalysisService.extract_claims_from_evidence([gdelt_ev])
        self.assertEqual(len(claims), 0, "Unrelated Patna article must not generate incident claims")

    # -------------------------------------------------------------------------
    # TEST 3: Example.com Archive Excluded
    # -------------------------------------------------------------------------
    def test_03_example_com_archive_excluded(self):
        example_ev = make_test_provenance(
            source_provider="wayback-snapshot",
            source_type=SourceType.ARCHIVED_DOCUMENT,
            original_source_url="http://example.com/",
            sanitized_request_parameters={"original_url": "http://example.com/"},
            normalized_data={"extracted_title": "Example Domain", "extracted_text": "This domain is for use in illustrative examples..."}
        )
        claims = ClaimAnalysisService.extract_claims_from_evidence([example_ev])
        self.assertEqual(len(claims), 0, "Placeholder example.com records must not generate claims")

        report = self.agent._build_investigation_report(
            inv_id="test-inv-01",
            plan=self.delhi_plan,
            evidence=[example_ev],
            claims=[],
            conflicts=[],
            gaps=[],
            duration_seconds=1.0,
            steps=[]
        )
        self.assertEqual(len(report.timeline), 0, "Example.com must never enter incident timeline")

    # -------------------------------------------------------------------------
    # TEST 4: Data Regime Uncertainty Preserved
    # -------------------------------------------------------------------------
    def test_04_glofas_regime_uncertainty_preserved(self):
        glofas_ev = make_test_provenance(
            source_provider="open-meteo-flood",
            source_type=SourceType.MODELLED_HYDROLOGICAL_ESTIMATE,
            original_source_url="https://flood-api.open-meteo.com/v1/flood",
            sanitized_request_parameters={"start_date": "2024-07-01", "end_date": "2024-07-15"},
            normalized_data={
                "model_metadata": {
                    "primary_data_regime": "DATA_REGIME_UNVERIFIED",
                    "consolidated_reanalysis_cutoff": "2022-07-31"
                },
                "series": {
                    "time": ["2024-07-01", "2024-07-02", "2024-07-03"],
                    "river_discharge": [250.0, 480.0, 310.0]
                }
            }
        )
        claims = ClaimAnalysisService.extract_claims_from_evidence([glofas_ev])
        self.assertGreater(len(claims), 0)
        claim = claims[0]
        self.assertEqual(claim.claim_type, ClaimType.MODELLED_HYDROLOGICAL_ESTIMATE)
        self.assertIn("DATA_REGIME_UNVERIFIED", claim.statement)
        self.assertIn("DATA_REGIME_UNVERIFIED", claim.confidence_explanation)
        self.assertIn("Does NOT represent river gauge water level", claim.confidence_explanation)

    # -------------------------------------------------------------------------
    # TEST 5: Duplicate News Sources Not Counted as Independent Corroboration
    # -------------------------------------------------------------------------
    def test_05_syndicated_news_not_counted_as_independent_corroboration(self):
        art1 = {
            "title": "Around 35 , 000 people clean 70 Yamuna ghats in Delhi ; Amit Shah to launch projects",
            "url": "https://aninews.in/1.html",
            "domain": "aninews.in",
            "seendate_raw": "20261019T151500Z"
        }
        art2 = {
            "title": "Around 35 , 000 people clean 70 Yamuna ghats in Delhi ; Amit Shah to launch projects",
            "url": "https://news.webindia123.com/2.html",
            "domain": "news.webindia123.com",
            "seendate_raw": "20261019T214500Z"
        }
        evaluated = EpistemicRelevanceEvaluator.evaluate_article_batch(
            [art1, art2],
            target_location="Delhi",
            target_river_or_system="Yamuna"
        )
        self.assertEqual(len(evaluated), 2)
        self.assertFalse(evaluated[0]["is_syndicated_duplicate"])
        self.assertTrue(evaluated[1]["is_syndicated_duplicate"])
        self.assertFalse(evaluated[1]["admitted_to_claims"], "Syndicated duplicate must not be admitted to claims")

    # -------------------------------------------------------------------------
    # TEST 6: Zero Conflicts Caveat for Sparse Evidence
    # -------------------------------------------------------------------------
    def test_06_zero_conflicts_insufficient_evidence_caveat(self):
        weather_ev = make_test_provenance(
            source_provider="open-meteo",
            source_type=SourceType.MODELLED_REANALYSIS,
            original_source_url="https://archive-api.open-meteo.com/v1/archive",
            sanitized_request_parameters={"latitude": 28.6139, "longitude": 77.2090},
            normalized_data={
                "resolved_coordinates": {"latitude": 28.5, "longitude": 77.25},
                "series": {
                    "time": ["2024-07-01T00:00", "2024-07-01T01:00"],
                    "precipitation": [0.0, 5.2],
                    "temperature_2m": [28.0, 29.5]
                }
            }
        )
        raw_claims = ClaimAnalysisService.extract_claims_from_evidence([weather_ev])
        analyzed_claims, conflicts = ClaimAnalysisService.cross_examine_and_detect_conflicts(raw_claims, [weather_ev])

        self.assertEqual(len(conflicts), 0)
        for c in analyzed_claims:
            self.assertIn("INSUFFICIENT_RELEVANT_EVIDENCE", c.confidence_explanation)

    # -------------------------------------------------------------------------
    # TEST 7: Retrieval Timestamps Excluded from Incident Chronology
    # -------------------------------------------------------------------------
    def test_07_retrieval_timestamps_excluded_from_incident_chronology(self):
        now_dt = datetime.now(timezone.utc)
        weather_ev = make_test_provenance(
            source_provider="open-meteo",
            source_type=SourceType.MODELLED_REANALYSIS,
            original_source_url="https://archive-api.open-meteo.com/v1/archive",
            retrieval_timestamp_utc=now_dt,
            event_timestamp_utc=None,
            normalized_data={
                "resolved_coordinates": {"latitude": 28.5, "longitude": 77.25},
                "series": {
                    "time": ["2024-07-05T06:00"],
                    "precipitation": [45.2]
                }
            }
        )
        report = self.agent._build_investigation_report(
            inv_id="test-inv-01",
            plan=self.delhi_plan,
            evidence=[weather_ev],
            claims=[],
            conflicts=[],
            gaps=[],
            duration_seconds=1.0,
            steps=[]
        )
        self.assertGreater(len(report.timeline), 0)
        t_event = report.timeline[0]
        self.assertNotIn("(Retrieved)", t_event.date_str)
        self.assertIn("2024-07-05", t_event.date_str)
        self.assertIn("Peak Precipitation", t_event.date_str)
        self.assertIn("Modelled Extrema", t_event.date_str)

    # -------------------------------------------------------------------------
    # TEST 8: OSM Truncation Disclosed & Drainage Status Checked
    # -------------------------------------------------------------------------
    def test_08_osm_truncation_disclosed_and_drainage_checked(self):
        osm_ev = make_test_provenance(
            source_provider="openstreetmap-overpass",
            source_type=SourceType.MAPPED_GEOSPATIAL_BASELINE,
            original_source_url="https://overpass-api.de/api/interpreter",
            normalized_data={
                "features_count": 30,
                "feature_collection": {
                    "features": [
                        {"properties": {"tags": {"highway": "secondary"}}} for _ in range(30)
                    ]
                }
            }
        )
        report = self.agent._build_investigation_report(
            inv_id="test-inv-01",
            plan=self.delhi_plan,
            evidence=[osm_ev],
            claims=[],
            conflicts=[],
            gaps=[],
            duration_seconds=1.0,
            steps=[]
        )
        geo = report.geographic_findings
        self.assertTrue(geo.is_truncated)
        self.assertIn("at least 30", geo.drainage_or_flood_context.lower())
        self.assertEqual(geo.category_breakdown.get("roads"), 30)
        self.assertEqual(geo.category_breakdown.get("culverts"), 0)
        self.assertEqual(geo.category_breakdown.get("drainage_waterways"), 0)
        self.assertFalse(geo.drainage_infrastructure_verified)
        self.assertIn("Drainage infrastructure was NOT verified", geo.drainage_or_flood_context)

    # -------------------------------------------------------------------------
    # TEST 9: Citation Hashes Reconcile with Evidence Cards
    # -------------------------------------------------------------------------
    def test_09_citation_hashes_reconcile(self):
        test_hash = "a1b2c3d4e5f67890123456789abcdef0123456789abcdef0123456789abcdef0"
        ev = make_test_provenance(
            source_provider="open-meteo",
            source_type=SourceType.MODELLED_REANALYSIS,
            response_sha256_hash=test_hash,
            normalized_data={}
        )
        report = self.agent._build_investigation_report(
            inv_id="test-inv-01",
            plan=self.delhi_plan,
            evidence=[ev],
            claims=[],
            conflicts=[],
            gaps=[],
            duration_seconds=1.0,
            steps=[]
        )
        self.assertEqual(len(report.source_citations), 1)
        cite = report.source_citations[0]
        self.assertEqual(cite["sha256_hash"], test_hash, "Citation hash must match stored evidence response_sha256_hash")
        self.assertNotEqual(cite["sha256_hash"], "N/A")

    # -------------------------------------------------------------------------
    # TEST 10: Cached Provider States Correctly Displayed
    # -------------------------------------------------------------------------
    def test_10_cached_provider_states_audited(self):
        ev_cache = make_test_provenance(
            source_provider="open-meteo",
            source_type=SourceType.MODELLED_REANALYSIS,
            cache_status="HIT",
            response_sha256_hash="3" * 64,
            normalized_data={}
        )
        audits, cov_status, is_live = audit_connector_outcomes(
            plan=self.delhi_plan,
            steps=[],
            evidence=[ev_cache]
        )
        self.assertEqual(audits["open-meteo"].outcome, ConnectorOutcome.CACHE_HIT)
        self.assertTrue(audits["open-meteo"].is_cached)
        self.assertFalse(is_live, "Investigation with CACHE_HIT must not be classified as fully live")
        self.assertEqual(audits["openstreetmap-overpass"].outcome, ConnectorOutcome.NOT_SELECTED)


if __name__ == "__main__":
    unittest.main()
