import pymongo

client = pymongo.MongoClient("mongodb://localhost:27017")
db = client["civic_black_box"]

print("--- Checking inv-6338f4627c85 ---")
rep = db.investigation_reports.find_one({"investigation_id": "inv-6338f4627c85"}, {"_id": 0})
if rep:
    print("Found in investigation_reports:")
    print("Query:", rep.get("query"))
    print("Location Name:", rep.get("geographic_findings", {}).get("location_name"))
    print("Coordinates:", rep.get("geographic_findings", {}).get("coordinates"))
    print("Coverage Status:", rep.get("coverage_status"))
else:
    print("NOT found in investigation_reports")

inv = db.investigations.find_one({"investigation_id": "inv-6338f4627c85"}, {"_id": 0})
if inv:
    print("Found in investigations collection:")
    print("Status:", inv.get("status"))
    print("Plan location:", inv.get("plan", {}).get("location_name"))
    print("Plan coords:", inv.get("plan", {}).get("coordinates"))
else:
    print("NOT found in investigations collection")

print("\n--- Listing all investigations in DB ---")
for doc in db.investigations.find({}, {"investigation_id": 1, "query": 1, "status": 1, "plan.location_name": 1, "plan.coordinates": 1}):
    print(doc)
