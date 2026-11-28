import sys
sys.path.insert(0, '.')
from pymongo import MongoClient
from app.services.ingestion import derive_searchable_text_and_geo
from app.schemas.evidence import EvidenceProvenance

client = MongoClient('mongodb://localhost:27017')
db = client['civic_black_box']

for eid in ['2b25ae16-c001-4349-9fe7-43fb11115542', 'face18e1-171c-4ff5-8edf-4b4b02f612e4']:
    rec = db.evidence_records.find_one({'evidence_id': eid})
    if rec:
        print('=== EID:', eid, '===')
        prov_dict = rec.get('provenance', {})
        prov = EvidenceProvenance(**prov_dict)
        text, geo = derive_searchable_text_and_geo(prov)
        print('Geo metadata:', geo)
        print('Derived text:', text)
        db.evidence_records.update_one(
            {'evidence_id': eid},
            {'$set': {'searchable_text': text, 'geographic_metadata': geo}}
        )
print('Successfully updated records in MongoDB.')
