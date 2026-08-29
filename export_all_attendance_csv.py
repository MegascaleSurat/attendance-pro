import os
import csv
import requests
from datetime import datetime
from pymongo import MongoClient

USER_API_URL = "http://10.27.1.36:8000/api/mega4dx/table/tbluser/rows?page=1&limit=1000000"
AUTH_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxIiwiZW1haWwiOiJtYXN0ZXJAY29tcGFueS5jb20iLCJyb2xlIjoiQWRtaW4iLCJ0YXJnZXRfZGF0YWJhc2UiOiJtZWdhNGR4IiwiZXhwIjoxNzgyOTkxNzE3fQ.Oulw1efbbscf0UzV0kq8r8Z65OGb6PLNVyCapQa9kxE"

client = MongoClient('mongodb://localhost:27017/')
db = client['FaceRecognitionSystem']
attendance_col = db['Attendance']

def get_users_map():
    headers = {
        "Accept": "application/json",
        "Authorization": f"Bearer {AUTH_TOKEN}"
    }
    try:
        r = requests.get(USER_API_URL, headers=headers, timeout=30)
        if r.status_code == 200:
            resp = r.json()
            users = resp.get("data", []) if isinstance(resp, dict) else resp
            user_map = {}
            for u in users:
                name = u.get('name')
                if name:
                    user_map[name.strip().lower()] = u.get('id')
            return user_map
        else:
            print(f"Failed to fetch users: {r.status_code}")
    except Exception as e:
        print(f"Error fetching users: {e}")
    return {}

def time_to_minutes(time_str):
    if not time_str or time_str == "00:00:00":
        return 0
    try:
        parts = time_str.split(':')
        return int(parts[0]) * 60 + int(parts[1])
    except:
        return 0

def export_all_data():
    user_map = get_users_map()
    if not user_map:
        print("No users fetched. Cannot map user IDs.")
        return

    # Fetch all days from MongoDB
    all_days = attendance_col.find().sort("date", 1) # Sort by date ascending

    csv_file = "all_attendance_export.csv"
    with open(csv_file, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["date", "employee_name", "user_id", "ispresent", "check_in", "check_out", "lunch_in", "lunch_out", "status", "total_minutes"])
        
        count = 0
        for day_data in all_days:
            date_str = day_data.get("date")
            attendance = day_data.get("attendance", {})
            
            for name, record in attendance.items():
                if "history" not in record:
                    continue
                    
                user_id = user_map.get(name.strip().lower())
                
                cols = {
                    "IN": "",
                    "LUNCH_IN": "",
                    "LUNCH_OUT": "",
                    "OUT": ""
                }
                
                for punch in record["history"]:
                    t_str = punch.get("time")
                    mode = punch.get("mode")
                    if t_str and mode in cols:
                        if mode in ["IN", "LUNCH_IN"] and not cols[mode]:
                            cols[mode] = t_str
                        elif mode in ["OUT", "LUNCH_OUT"]:
                            cols[mode] = t_str
                            
                total_work = record.get("total_work_live", record.get("total_work", "00:00:00"))
                total_hours_val = time_to_minutes(total_work)
                status_type = record.get("status_type", "Present")
                
                writer.writerow([
                    date_str,
                    name,
                    user_id if user_id else "NOT_FOUND",
                    True,
                    cols["IN"],
                    cols["OUT"],
                    cols["LUNCH_IN"],
                    cols["LUNCH_OUT"],
                    status_type,
                    total_hours_val
                ])
                count += 1
                
    print(f"Successfully exported {count} records to {csv_file}")

if __name__ == "__main__":
    export_all_data()
