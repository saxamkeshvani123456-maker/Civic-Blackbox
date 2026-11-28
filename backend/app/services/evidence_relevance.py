"""
CIVIC BLACK BOX — EVIDENCE RELEVANCE & INTEGRITY EVALUATION SERVICE
Enforces rigorous epistemic standards for public news discovery:
- Geographic relevance (incident perimeter vs unrelated regional news)
- Subject relevance (river water level, flood inundation vs administrative/political meetings)
- Temporal relevance (incident window vs crawler ingestion timestamps)
- Syndicated duplication detection (preventing wire re-publishers from falsely inflating corroboration)
"""

import re
from datetime import datetime, timezone
from enum import Enum
from typing import List, Dict, Any, Optional, Tuple


class ArticleRelevanceStatus(str, Enum):
    RELEVANT = "RELEVANT"
    PARTIALLY_RELEVANT = "PARTIALLY_RELEVANT"
    UNRELATED = "UNRELATED"
    RELEVANCE_UNVERIFIED = "RELEVANCE_UNVERIFIED"


class EpistemicRelevanceEvaluator:
    """
    Evaluates GDELT article discovery records against an incident inquiry
    to filter out false positives and preserve investigative accuracy.
    """

    # Unrelated regions that frequently co-occur in national Indian flood reporting
    UNRELATED_REGIONS = [
        "bihar", "patna", "ganga", "ganges", "uttarakhand", "madhya pradesh",
        "mp", "assam", "brahmaputra", "nepal", "bangladesh", "arunachal",
        "siang", "kashmir", "srinagar", "gujarat", "sabarmati", "mumbai",
        "maharashtra", "karnataka", "bengaluru", "chennai", "tamil nadu",
        "kerala", "odisha", "bhubaneswar"
    ]

    # Target keywords for Delhi Yamuna corridor
    DELHI_CORRIDOR_KEYWORDS = [
        "delhi", "new delhi", "yamuna", "nct", "ncr", "kashmere gate",
        "ito", "wazirabad", "okhla", "hathnikund", "red fort", "salimgarh",
        "ring road", "mayur vihar", "monastery market", "nigambodh"
    ]

    # Incident subject keywords
    FLOOD_SUBJECT_KEYWORDS = [
        "flood", "flooding", "water level", "waterlevel", "inundation",
        "inundate", "overflow", "overflowing", "submerged", "submerge",
        "waterlogging", "waterlog", "swollen", "spate", "danger mark",
        "warning mark", "evacuation", "relief camp", "barrage", "embankment",
        "hathnikund barrage", "drainage breach"
    ]

    # Disqualifying non-incident subjects
    UNRELATED_SUBJECT_PATTERNS = [
        (r"wildlife|ecological conservation|zoo|master plan to save wildlife", "Wildlife conservation policy; no flood or inundation telemetry"),
        (r"in delhi for key meetings|meeting with hm|cabinet|political alliance|politics|bjp|congress|aap|rally|election", "Administrative or political meeting in national capital; no civic flood telemetry"),
        (r"biogas plant|dairy inauguration|solar plant inauguration", "Municipal facility inauguration; unrelated to flood incident"),
        (r"pm visit|bilateral visit|tarique rahman|balen shah", "Diplomatic bilateral visit; unrelated to flood incident"),
        (r"infectious diseases|climate change effects|economic wrap", "General secondary editorial or health feature; not an incident observation"),
        (r"special package for bihar|bihar flood victims", "Bihar state disaster relief politics; outside Delhi Yamuna perimeter")
    ]

    @classmethod
    def normalize_title(cls, title: str) -> str:
        """Strips symbols, punctuation, and extra whitespace for similarity checking."""
        t = re.sub(r"[^\w\s]", " ", title.lower())
        return " ".join(t.split())

    @classmethod
    def compute_jaccard_similarity(cls, s1: str, s2: str) -> float:
        """Token-level Jaccard similarity between two normalized strings."""
        tokens1 = set(cls.normalize_title(s1).split())
        tokens2 = set(cls.normalize_title(s2).split())
        if not tokens1 or not tokens2:
            return 0.0
        intersection = tokens1.intersection(tokens2)
        union = tokens1.union(tokens2)
        return len(intersection) / len(union)

    @classmethod
    def extract_url_date(cls, url: str) -> Optional[str]:
        """Extracts ISO date (YYYY-MM-DD) embedded in article URL if available."""
        # Matches /2024/07/15/ or /2024-07-15/ or /20240715/
        m = re.search(r"/(20\d{2})[-/](0[1-9]|1[0-2])[-/](0[1-9]|[12]\d|3[01])/", url)
        if m:
            return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
        m2 = re.search(r"/(20\d{2})(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])", url)
        if m2:
            return f"{m2.group(1)}-{m2.group(2)}-{m2.group(3)}"
        return None

    @classmethod
    def evaluate_article(
        cls,
        article: Dict[str, Any],
        target_location: Optional[str] = "Delhi",
        target_river_or_system: Optional[str] = "Yamuna",
        target_start_date: Optional[str] = None,
        target_end_date: Optional[str] = None,
        previously_seen_titles: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Evaluates a single article record against target incident criteria.
        Returns a dict with explicit epistemic relevance classifications.
        """
        title = (article.get("title") or "").strip()
        url = (article.get("url") or "").strip()
        domain = (article.get("domain") or "").strip()
        seendate_raw = article.get("seendate_raw")

        lower_title = title.lower()
        lower_loc = (target_location or "delhi").lower()
        lower_river = (target_river_or_system or "yamuna").lower()

        # 1. Syndication / Duplicate Detection
        is_syndicated = False
        duplicate_primary = None
        if previously_seen_titles:
            for prev_t in previously_seen_titles:
                sim = cls.compute_jaccard_similarity(title, prev_t)
                if sim >= 0.70:  # High token overlap indicates syndicated wire copy
                    is_syndicated = True
                    duplicate_primary = prev_t
                    break

        if is_syndicated:
            return {
                "relevance_status": ArticleRelevanceStatus.UNRELATED.value,
                "geographic_relevance": "DUPLICATE_SYNDICATION",
                "temporal_relevance": "DUPLICATE_SYNDICATION",
                "subject_relevance": "DUPLICATE_SYNDICATION",
                "relevance_reason": f"Syndicated wire republishing with {domain} matching primary article ('{duplicate_primary[:50]}...'). Excluded to prevent false corroboration inflation.",
                "is_syndicated_duplicate": True,
                "admitted_to_claims": False,
                "publication_date_estimated": cls.extract_url_date(url)
            }

        # 2. Check for Disqualifying Subject Patterns
        for pat, reason in cls.UNRELATED_SUBJECT_PATTERNS:
            if re.search(pat, lower_title):
                return {
                    "relevance_status": ArticleRelevanceStatus.UNRELATED.value,
                    "geographic_relevance": "IRRELEVANT_SUBJECT",
                    "temporal_relevance": "NOT_ASSESSABLE",
                    "subject_relevance": f"EXCLUDED: {reason}",
                    "relevance_reason": f"Excluded from incident claims: {reason}",
                    "is_syndicated_duplicate": False,
                    "admitted_to_claims": False,
                    "publication_date_estimated": cls.extract_url_date(url)
                }

        # 3. Geographic Relevance Check
        # Does the article focus exclusively on another Indian state / river?
        has_other_region = any(reg in lower_title for reg in cls.UNRELATED_REGIONS)
        has_target_location = any(kw in lower_title for kw in cls.DELHI_CORRIDOR_KEYWORDS)

        if has_other_region and not ("yamuna" in lower_title and "delhi" in lower_title):
            other_found = [reg for reg in cls.UNRELATED_REGIONS if reg in lower_title]
            return {
                "relevance_status": ArticleRelevanceStatus.UNRELATED.value,
                "geographic_relevance": f"EXCLUDED_EXTERNAL_REGION: Focuses on {', '.join(other_found).title()}",
                "temporal_relevance": "NOT_ASSESSABLE",
                "subject_relevance": "REGIONAL_DISPERSION",
                "relevance_reason": (
                    f"Article pertains to external state/river systems ({', '.join(other_found).title()}); "
                    f"does not document physical flood conditions along the Delhi Yamuna corridor."
                ),
                "is_syndicated_duplicate": False,
                "admitted_to_claims": False,
                "publication_date_estimated": cls.extract_url_date(url)
            }

        # 4. Subject Matter Relevance
        has_flood_keywords = any(kw in lower_title for kw in cls.FLOOD_SUBJECT_KEYWORDS)
        has_river = lower_river in lower_title
        has_location = (lower_loc in lower_title) or any(k in lower_title for k in ("nct", "ncr", "yamuna"))

        # Temporal Relevance Evaluation
        url_date = cls.extract_url_date(url)
        temp_status = "DATE_UNVERIFIED_CRAWLER_SEENDATE_ONLY"
        if url_date and target_start_date and target_end_date:
            if target_start_date <= url_date <= target_end_date:
                temp_status = f"CONFIRMED_WITHIN_TARGET_WINDOW ({url_date})"
            else:
                temp_status = f"OUT_OF_TARGET_WINDOW ({url_date} vs target {target_start_date} to {target_end_date})"

        # 5. Final Classification Assignment
        if has_river and has_flood_keywords:
            status = ArticleRelevanceStatus.RELEVANT
            geo_desc = f"CONFIRMED: Directly references {target_river_or_system} River flood telemetry"
            subj_desc = "CONFIRMED: River water level, discharge, or flood condition"
            admitted = True
            reason = f"Explicitly reports on {target_river_or_system} River water level and flood conditions."
        elif has_location and has_flood_keywords:
            status = ArticleRelevanceStatus.RELEVANT
            geo_desc = f"CONFIRMED: Directly references {target_location} flood impact"
            subj_desc = "CONFIRMED: Localized urban inundation or waterlogging"
            admitted = True
            reason = f"Explicitly reports on flood conditions in {target_location}."
        elif has_river and any(k in lower_title for k in ("ghat", "riverfront", "wall", "project", "barrage", "clean")):
            status = ArticleRelevanceStatus.PARTIALLY_RELEVANT
            geo_desc = f"PROXIMATE: References {target_river_or_system} River corridor infrastructure"
            subj_desc = "BACKGROUND_CIVIC_CONTEXT: River corridor infrastructure/maintenance"
            admitted = True
            reason = f"Provides civic/infrastructure context on {target_river_or_system} River corridor, but does not measure acute flood peak."
        else:
            status = ArticleRelevanceStatus.UNRELATED
            geo_desc = "GENERAL_OR_AMBIGUOUS"
            subj_desc = "GENERAL_TOPIC_LACKS_INCIDENT_TELEMETRY"
            admitted = False
            reason = "Article lacks specific physical flood, river discharge, or municipal damage telemetry for the target incident."

        return {
            "relevance_status": status.value,
            "geographic_relevance": geo_desc,
            "temporal_relevance": temp_status,
            "subject_relevance": subj_desc,
            "relevance_reason": reason,
            "is_syndicated_duplicate": False,
            "admitted_to_claims": admitted,
            "publication_date_estimated": url_date
        }

    @classmethod
    def evaluate_article_batch(
        cls,
        articles: List[Dict[str, Any]],
        target_location: Optional[str] = "Delhi",
        target_river_or_system: Optional[str] = "Yamuna",
        target_start_date: Optional[str] = None,
        target_end_date: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Evaluates a batch of articles in sequence, tracking syndicated duplicates.
        Enriches each article dict with full epistemic audit metadata.
        """
        evaluated_articles: List[Dict[str, Any]] = []
        seen_titles: List[str] = []

        for art in articles:
            eval_res = cls.evaluate_article(
                article=art,
                target_location=target_location,
                target_river_or_system=target_river_or_system,
                target_start_date=target_start_date,
                target_end_date=target_end_date,
                previously_seen_titles=seen_titles
            )
            # Merge evaluation fields into article record
            enriched_art = dict(art)
            enriched_art.update(eval_res)
            evaluated_articles.append(enriched_art)

            title = (art.get("title") or "").strip()
            if title and not eval_res["is_syndicated_duplicate"]:
                seen_titles.append(title)

        return evaluated_articles
