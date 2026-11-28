import re
import string
from typing import Tuple, Dict, Any

class EvidenceGroundingValidator:
    """
    Validates that a candidate claim is genuinely grounded in retrieved evidence.
    Goes beyond simple verbatim matching by checking:
    1. Exact normalized substring containment
    2. Punctuation/whitespace invariant match
    3. Token-level containment and overlap ratio
    """

    @staticmethod
    def normalize_text(text: str) -> str:
        """Strip punctuation, lowercase, and collapse multiple spaces."""
        text = text.lower()
        text = text.translate(str.maketrans("", "", string.punctuation))
        return " ".join(text.split())

    @classmethod
    def validate_grounding(
        cls,
        verbatim_quote: str,
        source_chunk_text: str,
        token_overlap_threshold: float = 0.70
    ) -> Tuple[bool, Dict[str, Any]]:
        """
        Validates claim quote against the source chunk text.
        Returns (is_valid, validation_metadata).
        """
        if not verbatim_quote or not source_chunk_text:
            return False, {"reason": "Empty quote or source text"}

        # Level 1: Exact substring containment
        if verbatim_quote in source_chunk_text:
            return True, {
                "match_type": "EXACT_SUBSTRING",
                "confidence": 1.0,
                "token_overlap": 1.0
            }

        # Level 2: Normalized whitespace and punctuation invariant match
        norm_quote = cls.normalize_text(verbatim_quote)
        norm_chunk = cls.normalize_text(source_chunk_text)

        if norm_quote in norm_chunk:
            return True, {
                "match_type": "NORMALIZED_SUBSTRING",
                "confidence": 0.95,
                "token_overlap": 1.0
            }

        # Level 3: Token-level containment ratio
        quote_tokens = set(norm_quote.split())
        chunk_tokens = set(norm_chunk.split())

        if not quote_tokens:
            return False, {"reason": "Quote contains no valid alphanumeric tokens"}

        matched_tokens = quote_tokens.intersection(chunk_tokens)
        containment_ratio = len(matched_tokens) / len(quote_tokens)

        if containment_ratio >= token_overlap_threshold:
            return True, {
                "match_type": "TOKEN_CONTAINMENT",
                "confidence": round(containment_ratio, 2),
                "token_overlap": round(containment_ratio, 2),
                "matched_token_count": len(matched_tokens),
                "total_quote_tokens": len(quote_tokens)
            }

        return False, {
            "match_type": "FAILED",
            "confidence": round(containment_ratio, 2),
            "token_overlap": round(containment_ratio, 2),
            "reason": f"Token overlap {containment_ratio:.2f} is below required threshold {token_overlap_threshold}"
        }
