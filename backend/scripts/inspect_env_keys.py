from pathlib import Path

env_file = Path("C:/Users/HP/Desktop/code/CivicBlackBox/frontend/.env.local")
if env_file.exists():
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            print(f"Key: {k.strip()} | Has value: {bool(v.strip())} | Length: {len(v.strip())}")
else:
    print(".env.local not found!")
