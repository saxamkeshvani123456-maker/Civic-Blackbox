#!/usr/bin/env python3
import sys
import json
from pathlib import Path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import asyncio
from app.db.mongodb import MongoDBManager

async def run():
    await MongoDBManager.connect()
    db = MongoDBManager.get_database()
    inv = await db["investigations"].find_one({"investigation_id": "inv-628c3b0bc001"})
    print("="*60)
    print("STEPS IN inv-628c3b0bc001:")
    print("="*60)
    for idx, s in enumerate(inv.get("steps", [])):
        print(f"Step {idx+1}: [{s.get('step_type')}] status: {s.get('status')} | tool: {s.get('tool_or_provider')}")
        print(f"   Desc: {s.get('description')}")
        print(f"   Details: {s.get('details')}")
    await MongoDBManager.close()

if __name__ == "__main__":
    asyncio.run(run())
