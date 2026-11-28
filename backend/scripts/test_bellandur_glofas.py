import httpx

lat, lon = 12.9371, 77.6720
url = f"https://flood-api.open-meteo.com/v1/flood?latitude={lat}&longitude={lon}&start_date=2024-05-01&end_date=2024-05-31&models=seamless_v4&daily=river_discharge&timezone=GMT&cell_selection=land"

with httpx.Client(timeout=15.0) as client:
    r = client.get(url)
    print("Status:", r.status_code)
    if r.status_code == 200:
        data = r.json()
        print("Resolved Lat:", data.get("latitude"))
        print("Resolved Lon:", data.get("longitude"))
        daily = data.get("daily", {})
        discharge = daily.get("river_discharge", [])
        print("Discharge count:", len(discharge))
        non_null = [d for d in discharge if d is not None]
        print("Non-null count:", len(non_null))
        if non_null:
            print("Min:", min(non_null), "Max:", max(non_null), "Mean:", sum(non_null)/len(non_null))
        else:
            print("All values are None! No GloFAS river channel mapped at this location!")
