import httpx

client = httpx.Client(timeout=10.0)

# 1. Check investigation inv-628c3b0bc001
res = client.get("http://127.0.0.1:8000/api/v1/investigations/inv-628c3b0bc001")
data = res.json()
report = data.get("report") or {}

print("=== Investigation inv-628c3b0bc001 ===")
print("contradiction_status:", report.get("contradiction_status"))
print("contradiction_summary:", report.get("contradiction_summary"))

print("\n--- Supporting Evidence Summaries ---")
for s in report.get("supporting_evidence", []):
    print(f"[{s.get('provider')}] {s.get('evidence_id')}")
    print(f"  Summary snippet: {s.get('summary')[:120]}")

print("\n--- Claims Statements ---")
for c in report.get("claims_analysis", []):
    print(f"[{c.get('source_provider')}] {c.get('claim_id')}")
    print(f"  Statement: {c.get('statement')}")

# 2. Check RAG retrieve on GloFAS
r_rag = client.post("http://127.0.0.1:8000/api/v1/rag/retrieve", json={"query": "Yamuna river streamflow GloFAS discharge", "limit": 3})
rag_data = r_rag.json()
print("\n=== RAG Retrieve Top Hit for GloFAS ===")
for hit in rag_data.get("evidence", [])[:1]:
    print(f"[{hit.get('source_provider')}] {hit.get('evidence_id')}")
    print(f"  Content text: {hit.get('content_text')[:150]}")
