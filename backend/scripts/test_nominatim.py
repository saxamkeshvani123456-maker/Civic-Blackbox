import httpx

test_queries = [
    "Bellandur Lake",
    "Bellandur, Bengaluru, Karnataka, India",
    "Bengaluru, Karnataka",
    "Delhi, India"
]

headers = {
    "User-Agent": "CivicBlackBox/1.0 (forensic-investigation-platform; civic@local)"
}

with httpx.Client(headers=headers, timeout=10.0) as client:
    for q in test_queries:
        url = "https://nominatim.openstreetmap.org/search"
        params = {
            "q": q,
            "format": "jsonv2",
            "addressdetails": 1,
            "extratags": 1,
            "limit": 3
        }
        try:
            r = client.get(url, params=params)
            print(f"\n=== Query: {q} (Status: {r.status_code}) ===")
            if r.status_code == 200:
                results = r.json()
                for i, res in enumerate(results):
                    lat = res.get("lat")
                    lon = res.get("lon")
                    name = res.get("name")
                    display_name = res.get("display_name")
                    category = res.get("category")
                    place_type = res.get("type")
                    bbox = res.get("boundingbox")
                    print(f" Hit {i+1}: name='{name}', type={category}/{place_type}, lat={lat}, lon={lon}, bbox={bbox}")
                    print(f"        display_name='{display_name[:90]}...'")
            else:
                print(f" Failed: {r.text[:100]}")
        except Exception as e:
            print(f" Error: {e}")
