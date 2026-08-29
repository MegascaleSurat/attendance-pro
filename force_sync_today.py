import os
import json
import base64
import requests
from datetime import datetime
from pymongo import MongoClient

# Setup paths and connections
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ATTENDANCE_IMG_ROOT = os.path.join(BASE_DIR, "attendance")
LIVE_SYNC_URL = os.getenv("LIVE_SYNC_URL", "https://mega4dx.megascale.co.in/backend/api/attendance")
url = f"{LIVE_SYNC_URL}/sync-scan"
secret = os.getenv("LIVE_SYNC_SECRET", "LOCAL_TEST_KEY")

client = MongoClient('mongodb://localhost:27017/')
db = client['FaceRecognitionSystem']
attendance_col = db['Attendance']

def force_sync_today():
    today = datetime.now().strftime('%Y-%m-%d')
    day_data = attendance_col.find_one({"date": today})
    
    if not day_data or not day_data.get("attendance"):
        print(f"No attendance data found for {today}.")
        return

    print(f"Found attendance data for {today}. Syncing to live server...")
    success_count = 0
    fail_count = 0

    for name, record in day_data["attendance"].items():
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
            img_path = os.path.join(ATTENDANCE_IMG_ROOT, today, filename)
            
            raw_base64 = None
            if os.path.exists(img_path):
                try:
                    with open(img_path, "rb") as f:
                        raw_base64 = base64.b64encode(f.read()).decode('utf-8')
                except:
                    pass
            
            payload = {
                "secret": secret,
                "name": name, 
                "mode": mode, 
                "time": t_str, 
                "date": today, 
                "total_work": total_work, 
                "status_type": status_type,
                "imageBase64": raw_base64, 
                "filename": filename
            }
            
            try:
                response = requests.post(url, json=payload, timeout=30)
                if response.status_code == 200:
                    print(f"Synced {name} - {mode} at {t_str}")
                    success_count += 1
                else:
                    print(f"Failed to sync {name} - {mode}: {response.status_code} {response.text}")
                    fail_count += 1
            except Exception as e:
                print(f"Error syncing {name} - {mode}: {e}")
                fail_count += 1
                
    print(f"\nDone! Successfully synced: {success_count}, Failed: {fail_count}")

if __name__ == "__main__":
    force_sync_today()
