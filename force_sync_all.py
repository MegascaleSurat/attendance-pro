import os
import json
import base64
import requests
from datetime import datetime, timedelta
from pymongo import MongoClient

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ATTENDANCE_IMG_ROOT = os.path.join(BASE_DIR, "attendance")
LIVE_SYNC_URL = os.getenv("LIVE_SYNC_URL", "https://mega4dx.megascale.co.in/backend/api/attendance")
url = f"{LIVE_SYNC_URL}/sync-scan"
secret = os.getenv("LIVE_SYNC_SECRET", "LOCAL_TEST_KEY")

client = MongoClient('mongodb://localhost:27017/')
db = client['FaceRecognitionSystem']
attendance_col = db['Attendance']

def force_sync_all(start_date="2026-05-01"):
    end_date = datetime.now().strftime('%Y-%m-%d')
    print(f"Fetching all data from {start_date} to {end_date}...")
    
    # Get all days >= start_date
    cursor = attendance_col.find({"date": {"$gte": start_date, "$lte": end_date}}).sort("date", 1)
    
    total_success = 0
    total_fail = 0

    for day_data in cursor:
        date_str = day_data["date"]
        att = day_data.get("attendance", {})
        if not att:
            continue
            
        print(f"\n--- Syncing data for {date_str} ---")
        day_success = 0
        day_fail = 0
        
        for name, record in att.items():
            if "history" not in record:
                continue
                
            status_type = record.get("status_type", "Present")
            total_work = record.get("total_work_live", record.get("total_work", "00:00:00"))

            for punch in record["history"]:
                t_str = punch.get("time")
                mode = punch.get("mode")
                if not t_str or not mode:
                    continue
                    
                filename = f"{t_str.replace(':','-')}_{name}_{mode}.jpg"
                img_path = os.path.join(ATTENDANCE_IMG_ROOT, date_str, filename)
                
                raw_base64 = None
                if os.path.exists(img_path):
                    try:
                        with open(img_path, "rb") as f:
                            raw_base64 = base64.b64encode(f.read()).decode('utf-8')
                    except Exception as e:
                        print(f"  Could not read image {filename}: {e}")
                
                payload = {
                    "secret": secret,
                    "name": name, 
                    "mode": mode, 
                    "time": t_str, 
                    "date": date_str, 
                    "total_work": total_work, 
                    "status_type": status_type,
                    "imageBase64": raw_base64, 
                    "filename": filename
                }
                
                try:
                    response = requests.post(url, json=payload, timeout=30)
                    if response.status_code == 200:
                        day_success += 1
                        total_success += 1
                    else:
                        print(f"  Failed to sync {name} - {mode} on {date_str}: HTTP {response.status_code}")
                        day_fail += 1
                        total_fail += 1
                except Exception as e:
                    print(f"  Error syncing {name} - {mode} on {date_str}: {e}")
                    day_fail += 1
                    total_fail += 1
                    
        print(f"Completed {date_str}: {day_success} success, {day_fail} failed")
        
    print(f"\n=========================================")
    print(f"ALL DONE! Grand Total: {total_success} success, {total_fail} failed.")
    print(f"=========================================")

if __name__ == "__main__":
    force_sync_all("2026-05-01")
