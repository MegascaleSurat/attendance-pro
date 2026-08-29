import os
import base64
import argparse
import csv
import io
from pathlib import Path
from datetime import datetime, timedelta

import requests
from pymongo import MongoClient

LIVE_BASE = os.getenv("LIVE_SYNC_URL", "https://mega4dx.megascale.co.in/backend/api/attendance")
SYNC_SECRET = os.getenv("LIVE_SYNC_SECRET", "LOCAL_TEST_KEY")
LOCAL_MONGO_URI = os.getenv("LOCAL_MONGO_URI", "mongodb://localhost:27017/")
LOCAL_DB_NAME = os.getenv("LOCAL_DB_NAME", "FaceRecognitionSystem")
ATTENDANCE_COLLECTION = "Attendance"
ATTENDANCE_IMG_ROOT = Path(__file__).resolve().parents[1] / "attendance"
CSV_LOG_FILE = Path(__file__).resolve().parents[1] / "data" / "mobile_attendance.csv"


def parse_args():
    parser = argparse.ArgumentParser(description="Sync local attendance and images to live Hostinger API.")
    parser.add_argument("--date", help="Date to sync, in YYYY-MM-DD format. Defaults to yesterday.")
    parser.add_argument("--upload-images", action="store_true", help="Upload attendance images for the date.")
    parser.add_argument("--skip-attendance", action="store_true", help="Do not sync attendance records; only upload images.")
    parser.add_argument("--all-dates", action="store_true", help="Sync all unique dates found in the CSV file.")
    parser.add_argument("--legacy", action="store_true", help="Use legacy endpoint-by-endpoint upload instead of batch.")
    return parser.parse_args()


def get_sync_date(date_arg) -> str:
    if date_arg:
        return datetime.strptime(date_arg, "%Y-%m-%d").strftime("%Y-%m-%d")
    return (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")


def get_all_dates_from_csv() -> list[str]:
    if not CSV_LOG_FILE.exists():
        return []
    dates = set()
    with open(CSV_LOG_FILE, newline="", encoding="utf-8") as csvfile:
        reader = csv.reader(csvfile)
        for row in reader:
            if len(row) < 1:
                continue
            date_val = row[0].strip()
            try:
                datetime.strptime(date_val, "%Y-%m-%d")
                dates.add(date_val)
            except ValueError:
                continue
    return sorted(list(dates))


def load_local_attendance_legacy(date_str: str):
    print(f"Reading local MongoDB attendance for {date_str}...")
    try:
        client = MongoClient(LOCAL_MONGO_URI, serverSelectionTimeoutMS=2000)
        db = client[LOCAL_DB_NAME]
        doc = db[ATTENDANCE_COLLECTION].find_one({"date": date_str})
        if doc and doc.get("attendance"):
            records = []
            for raw_name, record in doc["attendance"].items():
                name = raw_name.strip()
                if not name:
                    continue
                rec = {
                    "name": name,
                    "IN": record.get("IN"),
                    "OUT": record.get("OUT"),
                    "LUNCH_IN": record.get("LUNCH_IN"),
                    "LUNCH_OUT": record.get("LUNCH_OUT"),
                    "total_work": record.get("total_work") or record.get("totalTime"),
                    "status_type": record.get("status_type") or record.get("statusType") or "Absent",
                }
                records.append(rec)
            return records
    except Exception as e:
        print(f"Mongo connection failed: {e}. Falling back to CSV.")
    
    return load_attendance_rows_from_csv(date_str)


def load_attendance_rows_from_csv(date_str: str):
    if not CSV_LOG_FILE.exists():
        raise FileNotFoundError(f"CSV log file not found at {CSV_LOG_FILE}")

    records = []
    with open(CSV_LOG_FILE, newline="", encoding="utf-8") as csvfile:
        reader = csv.reader(csvfile)
        for row in reader:
            if len(row) < 4:
                continue
            row_date, time_str, name, mode = row[0].strip(), row[1].strip(), row[2].strip(), row[3].strip()
            if row_date != date_str:
                continue
            records.append({
                "name": name,
                "mode": mode,
                "time": time_str,
                "total_work": None,
                "status_type": "Present"
            })
    return records


def consolidate_attendance_to_csv_string(date_str: str):
    if not CSV_LOG_FILE.exists():
        raise FileNotFoundError(f"CSV log file not found at {CSV_LOG_FILE}")

    # Group punches by employee name
    punches_by_user = {}
    with open(CSV_LOG_FILE, newline="", encoding="utf-8") as csvfile:
        reader = csv.reader(csvfile)
        for row in reader:
            if len(row) < 4:
                continue
            row_date = row[0].strip()
            if row_date != date_str:
                continue
            
            time_str = row[1].strip()
            name = row[2].strip()
            mode = row[3].strip()
            
            if name not in punches_by_user:
                punches_by_user[name] = []
            punches_by_user[name].append((time_str, mode))

    consolidated_rows = []
    for name, user_punches in punches_by_user.items():
        user_punches.sort(key=lambda x: x[0])
        
        clock_in = ""
        clock_in_photo = ""
        lunch_in = ""
        lunch_in_photo = ""
        lunch_out = ""
        lunch_out_photo = ""
        clock_out = ""
        clock_out_photo = ""
        
        ins = [p for p in user_punches if p[1] == "IN"]
        if ins:
            clock_in = ins[0][0]
            clock_in_photo = f"{clock_in.replace(':', '-')}_{name}_IN.jpg"
            
        lunch_ins = [p for p in user_punches if p[1] in ("LUNCH_IN", "BREAK_IN")]
        if lunch_ins:
            lunch_in = lunch_ins[0][0]
            lunch_in_photo = f"{lunch_in.replace(':', '-')}_{name}_{lunch_ins[0][1]}.jpg"
            
        lunch_outs = [p for p in user_punches if p[1] in ("LUNCH_OUT", "BREAK_OUT")]
        if lunch_outs:
            lunch_out = lunch_outs[0][0]
            lunch_out_photo = f"{lunch_out.replace(':', '-')}_{name}_{lunch_outs[0][1]}.jpg"
            
        outs = [p for p in user_punches if p[1] == "OUT"]
        if outs:
            clock_out = outs[-1][0]
            clock_out_photo = f"{clock_out.replace(':', '-')}_{name}_OUT.jpg"
            
        consolidated_rows.append({
            "name": name,
            "clock_in": clock_in,
            "clock_in_photo": clock_in_photo,
            "lunch_in": lunch_in,
            "lunch_in_photo": lunch_in_photo,
            "lunch_out": lunch_out,
            "lunch_out_photo": lunch_out_photo,
            "clock_out": clock_out,
            "clock_out_photo": clock_out_photo
        })
        
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "name", "clock in", "clock in photo", 
        "lunch in", "lunch in photo", 
        "lunch out", "lunch out photo", 
        "clock out", "clock out photo"
    ])
    for row in consolidated_rows:
        writer.writerow([
            row["name"], 
            row["clock_in"], row["clock_in_photo"], 
            row["lunch_in"], row["lunch_in_photo"], 
            row["lunch_out"], row["lunch_out_photo"], 
            row["clock_out"], row["clock_out_photo"]
        ])
        
    return output.getvalue(), consolidated_rows


def load_images_for_date(date_str: str) -> list[dict]:
    images_dir = ATTENDANCE_IMG_ROOT / date_str
    if not images_dir.exists():
        print(f"No image folder found at {images_dir}")
        return []

    images_payload = []
    for image_path in sorted(images_dir.iterdir()):
        if not image_path.is_file():
            continue
        if image_path.suffix.lower() not in ('.jpg', '.jpeg', '.png'):
            continue
        with open(image_path, "rb") as f:
            image_bytes = f.read()
        images_payload.append({
            "filename": image_path.name,
            "imageBase64": base64.b64encode(image_bytes).decode("ascii")
        })
    return images_payload


def sync_date_batch(date_str: str, upload_images_flag: bool, skip_attendance_flag: bool) -> bool:
    print(f"\n--- Starting Batch Sync for {date_str} ---")
    
    csv_base64 = None
    if not skip_attendance_flag:
        try:
            csv_string, rows = consolidate_attendance_to_csv_string(date_str)
            if rows:
                csv_base64 = base64.b64encode(csv_string.encode('utf-8')).decode('ascii')
                print(f"Consolidated CSV generated with {len(rows)} employees.")
            else:
                print(f"No attendance data found in CSV for {date_str}.")
        except Exception as e:
            print(f"Error consolidating CSV for {date_str}: {e}")
            
    images_payload = []
    if upload_images_flag:
        images_payload = load_images_for_date(date_str)
        print(f"Loaded {len(images_payload)} images for upload.")

    if not csv_base64 and not images_payload:
        print(f"Nothing to sync for date {date_str}.")
        return False

    url = f"{LIVE_BASE}/upload-batch"
    payload = {
        "secret": SYNC_SECRET,
        "date": date_str,
        "csvBase64": csv_base64,
        "images": images_payload if images_payload else None
    }
    
    print(f"Sending request to {url}...")
    response = requests.post(url, json=payload, timeout=300)
    try:
        response.raise_for_status()
    except requests.exceptions.HTTPError:
        print("Batch sync failed with status:", response.status_code)
        try:
            print("Server response:", response.text)
        except Exception:
            pass
        raise
    
    print(f"Batch sync successful for {date_str}:", response.json())
    return True


def send_attendance_batch_legacy(date_str: str, attendance_data: list[dict]):
    url = f"{LIVE_BASE}/import-day"
    payload = {
        "secret": SYNC_SECRET,
        "date": date_str,
        "attendanceData": attendance_data
    }
    print(f"Sending {len(attendance_data)} attendance records to {url} (Legacy)...")
    response = requests.post(url, json=payload, timeout=60)
    response.raise_for_status()
    return response.json()


def upload_images_legacy(date_str: str):
    images_dir = ATTENDANCE_IMG_ROOT / date_str
    if not images_dir.exists():
        print(f"No image folder found at {images_dir}")
        return []

    results = []
    for image_path in sorted(images_dir.iterdir()):
        if not image_path.is_file():
            continue
        print(f"Uploading image (Legacy): {image_path.name}")
        with open(image_path, "rb") as f:
            image_bytes = f.read()

        payload = {
            "secret": SYNC_SECRET,
            "date": date_str,
            "filename": image_path.name,
            "imageBase64": base64.b64encode(image_bytes).decode("ascii")
        }
        url = f"{LIVE_BASE}/upload-image"
        response = requests.post(url, json=payload, timeout=120)
        response.raise_for_status()
        results.append({"image": image_path.name, "response": response.json()})

    return results


def main():
    args = parse_args()
    
    if args.all_dates:
        dates_to_sync = get_all_dates_from_csv()
        print(f"Found {len(dates_to_sync)} unique dates in CSV to sync: {dates_to_sync}")
    else:
        dates_to_sync = [get_sync_date(args.date)]
        print(f"Syncing date: {dates_to_sync[0]}")

    for date_str in dates_to_sync:
        if args.legacy:
            if not args.skip_attendance:
                attendance_data = load_local_attendance_legacy(date_str)
                if attendance_data:
                    res = send_attendance_batch_legacy(date_str, attendance_data)
                    print("Legacy attendance sync result:", res)
            if args.upload_images:
                res = upload_images_legacy(date_str)
                print(f"Legacy uploaded {len(res)} images.")
        else:
            sync_date_batch(date_str, upload_images_flag=args.upload_images, skip_attendance_flag=args.skip_attendance)


if __name__ == "__main__":
    main()
