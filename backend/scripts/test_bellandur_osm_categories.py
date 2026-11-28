import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx
from app.connectors.overpass import (
    BoundingBox,
    InfrastructureCategory,
    OSM_CATEGORY_FILTERS,
    build_overpass_ql,
    OverpassQuery
)

bbox = BoundingBox(south=12.925, west=77.645, north=12.945, east=77.685)
categories = [
    InfrastructureCategory.ROADS,
    InfrastructureCategory.BRIDGES,
    InfrastructureCategory.CULVERTS,
    InfrastructureCategory.DRAINAGE,
    InfrastructureCategory.WATERWAYS,
    InfrastructureCategory.EMERGENCY_SERVICES,
]

mirror = "https://overpass-api.de/api/interpreter"

headers = {
    "User-Agent": "CivicBlackBox/1.0 (+https://github.com/CivicBlackBox)",
    "Accept": "application/json"
}

with httpx.Client(timeout=30.0, headers=headers) as client:
    for cat in categories:
        q = OverpassQuery(
            bbox=bbox,
            categories=[cat],
            query_timeout_seconds=20,
            max_elements=25
        )
        ql = build_overpass_ql(q)
        try:
            r = client.post(mirror, data={"data": ql})
            print(f"Cat: {cat.value:18} | Status: {r.status_code} | Elements: {len(r.json().get('elements', [])) if r.status_code == 200 else r.text[:60]}")
        except Exception as e:
            print(f"Cat: {cat.value:18} | Error: {e}")
