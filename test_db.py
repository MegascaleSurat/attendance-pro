import sys
import os
import json
sys.path.append(os.path.join("c:\\project\\MobilescanerPro", "mobilescaner"))
from core.database import attendance_col

doc = attendance_col.find_one({"date": "2026-06-01"})
if doc and "attendance" in doc and "Bindu Dhaduk" in doc["attendance"]:
    print(json.dumps(doc["attendance"]["Bindu Dhaduk"], indent=2))
else:
    print("Record not found for June 1st")
