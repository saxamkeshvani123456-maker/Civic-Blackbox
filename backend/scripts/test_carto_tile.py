import httpx
from pathlib import Path

env_file = Path("C:/Users/HP/Desktop/code/CivicBlackBox/frontend/.env.local")
carto_key = ""
for line in env_file.read_text(encoding="utf-8").splitlines():
    if line.startswith("NEXT_PUBLIC_CARTO_API_KEY="):
        carto_key = line.split("=", 1)[1].strip()

# Test various CARTO rastertiles URLs without printing key
urls_to_test = [
    f"https://basemaps.cartocdn.com/rastertiles/dark_all/0/0/0.png?key={carto_key}",
    f"https://basemaps.cartocdn.com/rastertiles/dark_all/0/0/0@2x.png?key={carto_key}",
    "https://basemaps.cartocdn.com/rastertiles/dark_all/0/0/0.png",
    f"https://a.basemaps.cartocdn.com/rastertiles/dark_all/0/0/0.png?key={carto_key}",
]

with httpx.Client(timeout=10.0) as client:
    for u in urls_to_test:
        masked = u.replace(carto_key, "REDACTED_KEY") if carto_key else u
        try:
            resp = client.get(u)
            content_type = resp.headers.get("content-type")
            print(f"URL: {masked}")
            print(f"Status: {resp.status_code} | Content-Type: {content_type} | Bytes: {len(resp.content)}")
            # Check if watermark header or message in response
            if resp.status_code != 200:
                print(f"Response body: {resp.text[:100]}")
        except Exception as e:
            print(f"URL {masked} failed: {e}")
