import os
import json
import base64
import requests
from datetime import datetime
from pymongo import MongoClient

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ATTENDANCE_IMG_ROOT = os.path.join(BASE_DIR, "attendance")
LIVE_SYNC_URL = os.getenv("LIVE_SYNC_URL", "https://mega4dx.megascale.co.in/backend/api/attendance")
secret = os.getenv("LIVE_SYNC_SECRET", "LOCAL_TEST_KEY")

client = MongoClient('mongodb://localhost:27017/')
db = client['FaceRecognitionSystem']
attendance_col = db['Attendance']

def push_perfect_csv(date_str=None):
    if not date_str:
        date_str = datetime.now().strftime('%Y-%m-%d')
        
    day_data = attendance_col.find_one({"date": date_str})
    if not day_data or not day_data.get("attendance"):
        print(f"No attendance data found for {date_str}.")
        return

    print(f"Building Perfect CSV and DB payload for {date_str}...")
    
    csv_lines = ["name,clock in,clock in photo,lunch in,lunch in photo,lunch out,lunch out photo,clock out,clock out photo"]
    import_data = []
    images_array = []
    
    for name, record in day_data["attendance"].items():
        if "history" not in record:
            continue
            
        cols = {
            "IN": {"times": [], "photos": []},
            "LUNCH_IN": {"times": [], "photos": []},
            "LUNCH_OUT": {"times": [], "photos": []},
            "OUT": {"times": [], "photos": []}
        }
        
        for punch in record["history"]:
            t_str = punch.get("time")
            mode = punch.get("mode")
            if not t_str or not mode or mode not in cols:
                continue
                
            filename = f"{t_str.replace(':','-')}_{name}_{mode}.jpg"
            if t_str not in cols[mode]["times"]:
                cols[mode]["times"].append(t_str)
                cols[mode]["photos"].append(filename)
                
                img_path = os.path.join(ATTENDANCE_IMG_ROOT, date_str, filename)
                if os.path.exists(img_path):
                    try:
                        with open(img_path, "rb") as f:
                            raw_base64 = base64.b64encode(f.read()).decode('utf-8')
                            images_array.append({
                                "filename": filename,
                                "imageBase64": raw_base64
                            })
                    except:
                        pass
        
        clock_in = " | ".join(cols["IN"]["times"])
        clock_in_photo = " | ".join(cols["IN"]["photos"])
        lunch_in = " | ".join(cols["LUNCH_IN"]["times"])
        lunch_in_photo = " | ".join(cols["LUNCH_IN"]["photos"])
        lunch_out = " | ".join(cols["LUNCH_OUT"]["times"])
        lunch_out_photo = " | ".join(cols["LUNCH_OUT"]["photos"])
        clock_out = " | ".join(cols["OUT"]["times"])
        clock_out_photo = " | ".join(cols["OUT"]["photos"])
        
        csv_lines.append(f'"{name}","{clock_in}","{clock_in_photo}","{lunch_in}","{lunch_in_photo}","{lunch_out}","{lunch_out_photo}","{clock_out}","{clock_out_photo}"')
        
        status_type = record.get("status_type", "Present")
        total_work = record.get("total_work_live", record.get("total_work", "00:00:00"))
        
        import_data.append({
            "name": name,
            "IN": clock_in,
            "OUT": clock_out,
            "LUNCH_IN": lunch_in,
            "LUNCH_OUT": lunch_out,
            "total_work": total_work,
            "status_type": status_type
        })

    csv_content = "\n".join(csv_lines) + "\n"
    csv_base64 = base64.b64encode(csv_content.encode('utf-8')).decode('utf-8')
    
    print("Pushing directly to /upload-batch to bypass Hostinger code...")
    batch_payload = {
        "secret": secret,
        "date": date_str,
        "csvBase64": csv_base64,
        "images": images_array
    }
    
    try:
        r1 = requests.post(f"{LIVE_SYNC_URL}/upload-batch", json=batch_payload, timeout=60)
        print(f"/upload-batch Response: {r1.status_code}")
    except Exception as e:
        print(f"Error on /upload-batch: {e}")

    print("Pushing directly to /import-day to update database...")
    import_payload = {
        "secret": secret,
        "date": date_str,
        "attendanceData": import_data
    }
    
    try:
        r2 = requests.post(f"{LIVE_SYNC_URL}/import-day", json=import_payload, timeout=60)
        print(f"/import-day Response: {r2.status_code}")
    except Exception as e:
        print(f"Error on /import-day: {e}")
        
    print("Done!")

if __name__ == "__main__":
    push_perfect_csv("2026-06-01")
    push_perfect_csv("2026-06-02")
