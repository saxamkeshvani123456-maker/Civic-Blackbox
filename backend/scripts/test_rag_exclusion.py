#!/usr/bin/env python3
import sys
import json
import httpx

client = httpx.Client(timeout=30.0)
res = client.post(
    "http://127.0.0.1:8000/api/v1/rag/query",
    json={"question": "What was the Yamuna river rainfall and flood streamflow discharge in Delhi July 2024?", "limit": 5, "score_threshold": 0.20}
)
print("Status:", res.status_code)
data = res.json()
print("synthesis_mode:", data.get("synthesis_mode"))
print("raw_matches_count:", data.get("raw_matches_count"))
print("unique_evidence_count:", data.get("unique_evidence_count"))
print("cited_evidence count:", len(data.get("cited_evidence", [])))
cited_ids = [c.get("evidence_id") for c in data.get("cited_evidence", [])]
print("cited_evidence IDs:", cited_ids)
print("Has cd145c7f... in cited IDs?:", "cd145c7f-3da6-4d51-abe2-20d2135447ba" in cited_ids)
assert "cd145c7f-3da6-4d51-abe2-20d2135447ba" not in cited_ids, "FAILED: cd145c7f should be excluded!"
print("SUCCESS: Excluded GDELT record was completely filtered out from RAG context!")
