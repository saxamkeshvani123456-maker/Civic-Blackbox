import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.geocoding import GeocodingService

cases = [
    ("Bellandur, Bengaluru, Karnataka, India", "Investigate waterlogging"),
    ("Bellandur Lake overflow and foam", "Bellandur Lake"),
    ("Bengaluru monsoon infrastructure", "Bengaluru, Karnataka"),
    ("Delhi Yamuna flooding", "Delhi, India"),
    ("Alien crash in Unknown Nowhere 999", None)
]

for q, hint in cases:
    res = GeocodingService.resolve_location(q, location_hint=hint)
    print(f"\nQuery: '{q}' | Hint: '{hint}'")
    print(f" -> Place: {res.resolved_place_name}")
    print(f" -> Type:  {res.geographic_feature_type}")
    print(f" -> Match: {res.geographic_match_status}")
    print(f" -> Coords: {res.resolved_coordinates}")
    print(f" -> BBox:   {res.bounding_box}")
    print(f" -> Notes:  {res.resolution_notes[:100]}...")
