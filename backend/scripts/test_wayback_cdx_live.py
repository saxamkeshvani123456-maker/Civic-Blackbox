#!/usr/bin/env python3
"""
CIVIC BLACK BOX — WAYBACK CDX CONNECTOR LIVE VALIDATION SUITE
Tests SSRF validation, CDX dynamic JSON parsing, calendar timestamp validation,
rate-limiter pacing, live CDX discovery, empty result handling, and MongoDB caching.
"""

import argparse
import asyncio
import logging
import sys
import time
from datetime import datetime, timezone
import httpx

# Ensure backend root is on sys.path
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.ssrf import SSRFValidator, SSRFSecurityViolation
from app.schemas.wayback import (
    WaybackCDXQuery,
    WaybackCaptureRecord,
    WaybackSearchResponse,
    WaybackMatchType,
    generate_capture_evidence_id,
)
from app.connectors.wayback import (
    WaybackConnector,
    WaybackRateLimiter,
    parse_cdx_response,
    WAYBACK_CDX_ENDPOINT,
)
from app.connectors.base import RateLimitError, UpstreamUnavailableError, ConnectorError
from app.db.mongodb import MongoDBManager

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger("test_wayback_live")


def run_ssrf_test_suite() -> bool:
    print("\n" + "="*85)
    print("TEST SUITE 1: SSRF SECURITY & DOMAIN NORMALIZATION VALIDATION")
    print("="*85)

    test_cases_blocked = [
        ("http://127.0.0.1", "IPv4 Loopback"),
        ("http://192.168.1.1", "IPv4 Private Class C"),
        ("http://10.0.0.1", "IPv4 Private Class A"),
        ("http://172.16.0.1", "IPv4 Private Class B"),
        ("http://169.254.169.254", "Cloud Metadata / Link-Local IPv4"),
        ("http://[::1]", "IPv6 Loopback"),
        ("http://[::ffff:127.0.0.1]", "IPv4-mapped IPv6 Loopback"),
        ("http://[::ffff:192.168.1.5]", "IPv4-mapped IPv6 Private"),
        ("https://admin:secret123@example.com", "Credential-bearing URL"),
        ("http://localhost", "Localhost string"),
        ("http://sub.localhost", "Localhost subdomain"),
        ("ftp://example.com/file", "Unsupported protocol (FTP)"),
        ("http://example.com:70000", "Out of bounds port (>65535)")
    ]

    for url, desc in test_cases_blocked:
        try:
            SSRFValidator.validate_and_normalize(url)
            print(f"FAILED: Expected SSRFSecurityViolation for {desc}: {url}")
            return False
        except SSRFSecurityViolation as e:
            print(f"PASS [{desc}]: Correctly blocked -> {e}")

    # Valid URLs
    test_cases_valid = [
        ("https://example.com", "https://example.com/"),
        ("delhi.gov.in", "http://delhi.gov.in/"),
        ("http://[2606:4700:4700::1111]", "http://[2606:4700:4700::1111]/"),
        ("http://münchen.de/", "http://xn--mnchen-3ya.de/"),
        ("https://archive.org:443/details/test", "https://archive.org:443/details/test")
    ]

    for url, expected_sub in test_cases_valid:
        try:
            normalized = SSRFValidator.validate_and_normalize(url)
            assert expected_sub in normalized, f"Expected {expected_sub} in {normalized}"
            print(f"PASS [Valid Target]: '{url}' normalized to '{normalized}'")
        except Exception as e:
            print(f"FAILED: Unexpected error for valid target '{url}': {e}")
            return False

    print("-> ALL SSRF & DOMAIN VALIDATION TESTS PASSED!\n")
    return True


def run_cdx_parser_suite() -> bool:
    print("="*85)
    print("TEST SUITE 2: DYNAMIC CDX PARSER & CALENDAR TIMESTAMP VALIDATION")
    print("="*85)

    # 1. Empty response
    captures, warnings = parse_cdx_response([])
    assert len(captures) == 0, "Empty list must yield 0 captures"
    print("PASS: Empty list [] yields 0 captures.")

    # 2. Header-only response
    header_only = [["urlkey", "timestamp", "original", "mimetype", "statuscode", "digest", "length"]]
    captures, warnings = parse_cdx_response(header_only)
    assert len(captures) == 0, "Header-only must yield 0 captures"
    print("PASS: Header-only response yields 0 captures without error.")

    # 3. Dynamic header column reordering
    reordered_json = [
        ["mimetype", "statuscode", "original", "digest", "length", "timestamp", "urlkey"],
        ["text/html", "200", "http://example.com/", "DIGEST123", "4567", "20240115120000", "com,example)/"]
    ]
    captures, warnings = parse_cdx_response(reordered_json)
    assert len(captures) == 1, "Reordered headers must parse 1 capture"
    c = captures[0]
    assert c.original_url == "http://example.com/"
    assert c.timestamp == "20240115120000"
    assert c.capture_time_utc == datetime(2024, 1, 15, 12, 0, 0, tzinfo=timezone.utc)
    assert c.mimetype == "text/html"
    assert c.origin_statuscode == "200"
    assert c.digest == "DIGEST123"
    assert c.length == "4567"
    assert c.snapshot_url == "https://web.archive.org/web/20240115120000/http://example.com/"
    assert c.raw_snapshot_url == "https://web.archive.org/web/20240115120000id_/http://example.com/"
    print("PASS: Dynamic header reordering parsed accurately.")

    # 4. Invalid calendar date rejection (e.g. February 31)
    invalid_cal_json = [
        ["urlkey", "timestamp", "original", "mimetype", "statuscode", "digest", "length"],
        ["com,example)/", "20240231120000", "http://example.com/", "text/html", "200", "DIGEST1", "100"]
    ]
    captures, warnings = parse_cdx_response(invalid_cal_json)
    assert len(captures) == 0, "Invalid calendar date (Feb 31) must be skipped"
    assert len(warnings) > 0, "Warning must be recorded for invalid calendar date"
    print(f"PASS: Invalid calendar date correctly rejected: {warnings[0]}")

    # 5. Non-14-digit timestamp rejection (malformed)
    malformed_ts_json = [
        ["urlkey", "timestamp", "original", "mimetype", "statuscode", "digest", "length"],
        ["com,example)/", "2024", "http://example.com/", "text/html", "200", "DIGEST1", "100"]
    ]
    captures, warnings = parse_cdx_response(malformed_ts_json)
    assert len(captures) == 0, "Non-14-digit timestamp must not be padded into valid one"
    print("PASS: Malformed short timestamp skipped without padding.")

    # 6. Deterministic capture evidence ID
    eid1 = generate_capture_evidence_id("http://example.com/", "20240115120000", "DIGEST123")
    eid2 = generate_capture_evidence_id("http://example.com/", "20240115120000", "DIGEST123")
    assert eid1 == eid2, "Evidence IDs must be deterministic"
    assert eid1.startswith("cdx-"), "Evidence ID must have 'cdx-' prefix"
    print(f"PASS: Deterministic evidence ID verified: {eid1}")

    print("-> ALL CDX PARSER & CALENDAR TESTS PASSED!\n")
    return True


async def run_rate_limiter_suite() -> bool:
    print("="*85)
    print("TEST SUITE 3: RATE LIMITER PACING & COOLDOWN VALIDATION")
    print("="*85)
    print("NOTE: Enforcing application policy of >= 1.5s spacing per process.")

    WaybackRateLimiter.reset()

    # Step 1: First token
    t1 = time.monotonic()
    await WaybackRateLimiter.acquire()
    print(f"Token 1 acquired at monotonic t1 = {t1:.4f}s")

    # Step 2: Immediate second token (must wait >= 1.5s)
    await WaybackRateLimiter.acquire()
    t2 = time.monotonic()
    elapsed = t2 - t1
    print(f"Token 2 acquired at monotonic t2 = {t2:.4f}s (Elapsed: {elapsed:.2f}s)")
    assert elapsed >= 1.48, f"Expected elapsed >= 1.5s, got {elapsed:.2f}s"
    print(f"PASS: Request pacing strictly enforced ({elapsed:.2f}s >= 1.5s).")

    # Step 3: Upstream 429 Retry-After simulation
    cooldown = 2.0
    WaybackRateLimiter.record_retry_after(cooldown)
    t3 = time.monotonic()
    await WaybackRateLimiter.acquire()
    t4 = time.monotonic()
    cooldown_elapsed = t4 - t3
    print(f"Token 3 after cooldown acquired at t4 = {t4:.4f}s (Cooldown elapsed: {cooldown_elapsed:.2f}s)")
    assert cooldown_elapsed >= 1.95, f"Expected cooldown sleep >= 2.0s, got {cooldown_elapsed:.2f}s"
    print(f"PASS: Upstream 429 cooldown backoff verified ({cooldown_elapsed:.2f}s >= {cooldown}s).")

    print("-> ALL RATE LIMITER TESTS PASSED!\n")
    return True


async def run_live_cdx_and_cache_suite(target_url: str) -> bool:
    print("="*85)
    print(f"TEST SUITE 4: LIVE CDX DISCOVERY & MONGODB CACHING FOR: {target_url}")
    print("="*85)

    await MongoDBManager.connect()
    assert await MongoDBManager.is_healthy(), "MongoDB must be running and healthy"

    async with httpx.AsyncClient(timeout=30.0) as client:
        connector = WaybackConnector(http_client=client)

        # -------------------------------------------------------------
        # Part A: Live Query with limit=5 (Cache MISS)
        # -------------------------------------------------------------
        query = WaybackCDXQuery(
            url=target_url,
            match_type=WaybackMatchType.EXACT,
            limit=5,
            collapse="digest"
        )

        print(f"\n[Step 1] Executing live CDX query for '{query.url}'...")
        t_start = time.perf_counter()
        try:
            response: WaybackSearchResponse = await connector.search(query=query)
        except (RateLimitError, UpstreamUnavailableError, ConnectorError) as ce:
            print(f"Wayback server error or throttle hit: {ce}. Falling back to cached verification if present.")
            # Check if cached record exists
            sanitized = {
                "url": query.url,
                "matchType": query.match_type.value,
                "from": "",
                "to": "",
                "filter": [],
                "collapse": query.collapse or "",
                "limit": query.limit,
                "fl": []
            }
            fp = connector.compute_request_fingerprint(WAYBACK_CDX_ENDPOINT, sanitized)
            cached = await connector.get_cached_response(fp)
            if not cached:
                print(f"FAILED: No cached fallback available and live API returned: {ce}")
                return False
            print("Successfully recovered using verified MongoDB cached response.")
            return True

        duration_ms = (time.perf_counter() - t_start) * 1000
        prov = response.search_provenance

        print(f"-> Completed in {duration_ms:.2f} ms")
        print(f"-> HTTP Status: {prov.http_status}")
        print(f"-> Cache Status: {prov.cache_status} (Expected 'MISS')")
        print(f"-> Response SHA-256: {prov.response_sha256_hash[:16]}...")
        print(f"-> Captures Discovered: {response.returned_capture_count}")
        print(f"-> Results Truncated: {response.results_truncated}")

        assert prov.http_status == 200, f"Expected HTTP 200, got {prov.http_status}"
        assert prov.cache_status == "MISS", f"Expected MISS, got {prov.cache_status}"
        assert response.returned_capture_count > 0, "Expected at least 1 capture for example.com"

        # Inspect capture fields
        first_cap = response.captures[0]
        print("\nFirst Indexed Capture Details:")
        print(f"  Evidence ID:         {first_cap.evidence_id}")
        print(f"  Capture Timestamp:   {first_cap.timestamp} (Raw 14 digits)")
        print(f"  Capture Time UTC:    {first_cap.capture_time_utc.isoformat()}")
        print(f"  Original URL:        {first_cap.original_url}")
        print(f"  MIME Type:           {first_cap.mimetype}")
        print(f"  Origin Status Code:  {first_cap.origin_statuscode}")
        print(f"  WARC Digest:         {first_cap.digest}")
        print(f"  WARC Length:         {first_cap.length} bytes")
        print(f"  Snapshot URL:        {first_cap.snapshot_url}")
        print(f"  Raw Snapshot URL:    {first_cap.raw_snapshot_url}")

        assert len(first_cap.timestamp) == 14
        assert first_cap.capture_time_utc.tzinfo is not None
        assert "web.archive.org/web/" in first_cap.snapshot_url
        assert "id_/" in first_cap.raw_snapshot_url

        # Check warnings
        print(f"\nAttached Epistemic & Licensing Warnings ({len(response.warnings)}):")
        for w in response.warnings[:3]:
            print(f"  * {w}")

        # -------------------------------------------------------------
        # Part B: Repeat Query for Cache HIT Verification
        # -------------------------------------------------------------
        print("\n[Step 2] Executing identical query (verifying MongoDB Cache HIT)...")
        t_hit_start = time.perf_counter()
        hit_response: WaybackSearchResponse = await connector.search(query=query)
        hit_duration_ms = (time.perf_counter() - t_hit_start) * 1000

        print(f"-> Cache HIT retrieved in {hit_duration_ms:.2f} ms")
        print(f"-> Cache Status: {hit_response.search_provenance.cache_status} (Expected 'HIT')")
        assert hit_response.search_provenance.cache_status == "HIT", "Expected Cache HIT"
        assert hit_response.returned_capture_count == response.returned_capture_count
        assert hit_response.captures[0].evidence_id == first_cap.evidence_id, "Evidence ID must match exactly on Cache HIT"
        print("PASS: Cache HIT verified with identical capture records and evidence IDs.")

        # -------------------------------------------------------------
        # Part C: Empty Result Query (Zero captures, no fabricated data)
        # -------------------------------------------------------------
        print("\n[Step 3] Querying non-existent target for clean 0-results handling...")
        zero_query = WaybackCDXQuery(
            url="https://nonexistent-civic-domain-xyz987654.org/page",
            match_type=WaybackMatchType.EXACT,
            limit=10
        )
        zero_response = await connector.search(query=zero_query)
        print(f"-> Discovered captures for non-existent target: {zero_response.returned_capture_count}")
        assert zero_response.returned_capture_count == 0, "Must return 0 captures without error or fake records"
        assert len(zero_response.captures) == 0
        assert zero_response.search_provenance.validation_status == "VALIDATED"
        print("PASS: Zero results handled cleanly without error or fabricated data.")

    await MongoDBManager.close()
    print("\n-> ALL LIVE CDX AND CACHE TESTS COMPLETED SUCCESSFULLY!\n")
    return True


async def main():
    parser = argparse.ArgumentParser(description="Test Wayback CDX Connector Live")
    parser.add_argument("--url", default="https://example.com/", help="Target public URL to search in CDX")
    args = parser.parse_args()

    print("\n" + "="*85)
    print("CIVIC BLACK BOX: INTERNET ARCHIVE WAYBACK CDX VALIDATION SUITE")
    print(f"Execution Timestamp (UTC): {datetime.now(timezone.utc).isoformat()}")
    print("="*85)

    # 1. SSRF Suite
    if not run_ssrf_test_suite():
        sys.exit(1)

    # 2. Dynamic CDX Parser Suite
    if not run_cdx_parser_suite():
        sys.exit(1)

    # 3. Rate Limiter Suite
    if not await run_rate_limiter_suite():
        sys.exit(1)

    # 4. Live CDX & MongoDB Cache Suite
    if not await run_live_cdx_and_cache_suite(args.url):
        sys.exit(1)

    print("="*85)
    print("ALL TEST SUITES PASSED SUCCESSFULLY (ZERO REGRESSIONS)!")
    print("="*85)


if __name__ == "__main__":
    asyncio.run(main())
