import httpx

lat, lon = 12.9371, 77.6720
url = f"https://archive-api.open-meteo.com/v1/archive?latitude={lat}&longitude={lon}&start_date=2024-05-01&end_date=2024-05-31&hourly=temperature_2m,precipitation&models=ecmwf_ifs&timezone=UTC"

with httpx.Client(timeout=15.0) as client:
    r = client.get(url)
    print("Weather Status:", r.status_code)
    if r.status_code == 200:
        data = r.json()
        print("Resolved Lat:", data.get("latitude"))
        print("Resolved Lon:", data.get("longitude"))
        precip = data.get("hourly", {}).get("precipitation", [])
        temps = data.get("hourly", {}).get("temperature_2m", [])
        valid_p = [p for p in precip if p is not None]
        valid_t = [t for t in temps if t is not None]
        print(f"Precip total: {sum(valid_p):.2f} mm | Peak hourly: {max(valid_p):.2f} mm")
        print(f"Temp min: {min(valid_t):.1f}°C | max: {max(valid_t):.1f}°C")
