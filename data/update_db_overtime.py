import sqlite3
from pymongo import MongoClient
import sys
import os

# Ensure imports work
sys.path.append(r"C:\project\MobilescanerPro\mobilescaner")
from core.config import DB_PATH
from core.time_utils import get_enhanced_record

try:
    mongo_client = MongoClient("mongodb://localhost:27017/", serverSelectionTimeoutMS=2000)
    db = mongo_client["FaceRecognitionSystem"]
    attendance_col = db["Attendance"]
    groups_col = db["Groups"]
    print("Connected to MongoDB for retroactive update...")
except Exception as e:
    print(f"MongoDB Connection Failed: {e}")
    sys.exit(1)

def retro_update():
    conn = sqlite3.connect(DB_PATH)
    docs = list(attendance_col.find())
    
    updated_count = 0
    for doc in docs:
        date_str = doc.get("date")
        att_data = doc.get("attendance", {})
        
        has_changes = False
        for name, record in att_data.items():
            row = conn.execute("SELECT group_name FROM registered_faces WHERE TRIM(name) = ?", (name.strip(),)).fetchone()
            emp_group = row[0] if row and len(row)>0 else 'Default'
            group_rules = groups_col.find_one({"group_name": emp_group}) or groups_col.find_one({"group_name": "Default"})
            
            enhanced = get_enhanced_record(name, date_str, record, group_rules=group_rules)
            
            # Check if status_type changed
            if record.get('status_type') != enhanced['status_type']:
                record['status_type'] = enhanced['status_type']
                has_changes = True
                
        if has_changes:
            attendance_col.update_one({"_id": doc["_id"]}, {"$set": {"attendance": att_data}})
            updated_count += 1
            
    conn.close()
    print(f"Successfully retroactively updated {updated_count} days in MongoDB to apply the new Overtime rules!")

if __name__ == '__main__':
    retro_update()
