import httpx
from pathlib import Path

env_file = Path("C:/Users/HP/Desktop/code/CivicBlackBox/frontend/.env.local")
carto_key = ""
for line in env_file.read_text(encoding="utf-8").splitlines():
    if line.startswith("NEXT_PUBLIC_CARTO_API_KEY="):
        carto_key = line.split("=", 1)[1].strip()

# Compare tile at Delhi/Bengaluru zoom 13
# Bengaluru ~12.97, 77.59 at zoom 13 is tile x=5862, y=3802
old_url = "https://a.basemaps.cartocdn.com/dark_all/13/5862/3802.png"
new_url = f"https://basemaps.cartocdn.com/rastertiles/dark_all/13/5862/3802.png?key={carto_key}"

with httpx.Client(timeout=10.0) as client:
    r_old = client.get(old_url)
    r_new = client.get(new_url)
    print(f"Old URL status: {r_old.status_code}, len={len(r_old.content)}")
    print(f"New URL status: {r_new.status_code}, len={len(r_new.content)}")
    # Check headers
    print("Old headers:", {k: v for k, v in r_old.headers.items() if "carto" in k.lower() or "error" in k.lower() or "warning" in k.lower()})
    print("New headers:", {k: v for k, v in r_new.headers.items() if "carto" in k.lower() or "error" in k.lower() or "warning" in k.lower()})
