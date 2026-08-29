import os
import time
import requests
from datetime import datetime, timedelta
from pymongo import MongoClient

USER_API_URL = "http://10.27.1.36:8000/api/mega4dx/table/tbluser/rows?page=1&limit=1000000"
ATTENDANCE_API_URL = "http://10.27.1.36:8000/api/mega4dx/table/tblattendance/rows"
ATTENDANCE_API_URL_BASE = "http://10.27.1.36:8000/api/mega4dx/table/tblattendance"

session = requests.Session()
session.headers.update({
    "Accept": "application/json",
    "Content-Type": "application/json"
})

client = MongoClient('mongodb://localhost:27017/')
db = client['FaceRecognitionSystem']
attendance_col = db['Attendance']

def authenticate_session():
    login_url = "http://10.27.1.36:8000/api/auth/central-login"
    try:
        r = session.post(login_url, json={
            "email": "master@company.com",
            "password": "admin123"
        }, timeout=10)
        if r.status_code == 200:
            token = r.json().get("token")
            if token:
                session.headers.update({
                    "Authorization": f"Bearer {token}"
                })
                print(f"[{datetime.now()}] Session authenticated successfully.")
                return True
        print(f"[{datetime.now()}] Session authentication failed: {r.status_code} {r.text}")
    except Exception as e:
        print(f"[{datetime.now()}] Error authenticating session: {e}")
    return False

def request_with_auth(method, url, **kwargs):
    try:
        r = getattr(session, method)(url, **kwargs)
        if r.status_code in [401, 403]:
            print(f"[{datetime.now()}] Auth expired (status {r.status_code}). Re-authenticating...")
            if authenticate_session():
                r = getattr(session, method)(url, **kwargs)
        return r
    except Exception as e:
        print(f"[{datetime.now()}] Connection error for {url}: {e}")
        try:
            if authenticate_session():
                return getattr(session, method)(url, **kwargs)
        except Exception as ex:
            print(f"[{datetime.now()}] Retry auth failed: {ex}")
        raise e

def get_users_map():
    try:
        r = request_with_auth("get", USER_API_URL, timeout=30)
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
            print(f"[{datetime.now()}] Failed to fetch users: {r.status_code} {r.text}")
    except Exception as e:
        print(f"[{datetime.now()}] Error fetching users: {e}")
    return {}

def get_existing_attendance(date_str):
    url = f"{ATTENDANCE_API_URL}?page=1&limit=1000000"
    try:
        r = request_with_auth("get", url, timeout=30)
        if r.status_code == 200:
            data = r.json()
            records = data.get("data", [])
            existing = {}
            for row in records:
                row_date = row.get("date")
                row_uid = row.get("user_id")
                if row_date and date_str in row_date and row_uid:
                    existing[row_uid] = {
                        "id": row.get("id"),
                        "check_in": row.get("check_in"),
                        "check_out": row.get("check_out"),
                        "lunch_in": row.get("lunch_in"),
                        "lunch_out": row.get("lunch_out"),
                        "total_hours": row.get("total_hours"),
                        "status": row.get("status"),
                        "why_side": row.get("why_side")
                    }
            return existing
    except Exception as e:
        print(f"[{datetime.now()}] Error fetching remote attendance: {e}")
    return {}

def time_to_minutes(time_str):
    if not time_str or time_str == "00:00:00":
        return 0
    try:
        parts = time_str.split(':')
        return int(parts[0]) * 60 + int(parts[1])
    except:
        return 0

def determine_source(date_str, name, record):
    # If source is explicitly set in MongoDB, use it
    if "source" in record:
        return record["source"]
    
    # If history is empty, it might be Absent/Holiday, default to Mobile Scanner
    history = record.get("history", [])
    if not history:
        return "Mobile Scanner"
    
    # Check if any image exists in attendance/<date_str>/ for this user
    base_dir = os.path.dirname(os.path.abspath(__file__))
    img_dir = os.path.join(base_dir, "attendance", date_str)
    if os.path.exists(img_dir):
        try:
            for filename in os.listdir(img_dir):
                if f"_{name}_" in filename:
                    return "Mobile Scanner"
        except:
            pass
                
    # If no images exist and there is history, it's likely a frontend edit!
    return "Frontend Edit"

def sync_attendance(date_str=None):
    if not date_str:
        date_str = datetime.now().strftime('%Y-%m-%d')
    today = date_str
    day_data = attendance_col.find_one({"date": today})
    
    if not day_data or not day_data.get("attendance"):
        return

    user_map = get_users_map()
    if not user_map:
        print(f"[{datetime.now()}] No users fetched. Aborting sync.")
        return

    existing_records = get_existing_attendance(today)

    new_rows = []
    update_count = 0

    for name, record in day_data["attendance"].items():
        if "history" not in record:
            continue
            
        user_id = user_map.get(name.strip().lower())
        if not user_id:
            continue
            
        cols = {
            "IN": None,
            "LUNCH_IN": None,
            "LUNCH_OUT": None,
            "OUT": None
        }
        
        for punch in record["history"]:
            t_str = punch.get("time")
            mode = punch.get("mode")
            if t_str and mode in cols:
                if mode in ["IN", "LUNCH_IN"] and cols[mode] is None:
                    cols[mode] = t_str
                elif mode in ["OUT", "LUNCH_OUT"]:
                    cols[mode] = t_str
                    
        total_work = record.get("total_work_live", record.get("total_work", "00:00:00"))
        total_hours_val = time_to_minutes(total_work) 
        status_type = record.get("status_type", "Present")
        why_side = determine_source(today, name, record)
        
        local_data = {
            "date": today,
            "ispresent": True,
            "check_in": cols["IN"],
            "check_out": cols["OUT"],
            "lunch_in": cols["LUNCH_IN"],
            "lunch_out": cols["LUNCH_OUT"],
            "status": status_type,
            "total_hours": total_hours_val,
            "user_id": user_id,
            "why_side": why_side
        }
        
        local_data = {k: v for k, v in local_data.items() if v is not None}
        
        if user_id in existing_records:
            remote_row = existing_records[user_id]
            # Check if any important field needs an update
            needs_update = False
            for k in ["check_in", "check_out", "lunch_in", "lunch_out", "total_hours", "status", "why_side"]:
                local_val = local_data.get(k)
                remote_val = remote_row.get(k)
                # handle total_hours comparison (number vs string or none)
                if k == "total_hours":
                    if local_val != 0 and remote_val != local_val:
                        needs_update = True
                        break
                elif local_val and local_val != remote_val:
                    needs_update = True
                    break
                    
            if needs_update:
                try:
                    update_url = f"{ATTENDANCE_API_URL_BASE}/rows/{remote_row['id']}"
                    r = request_with_auth("put", update_url, json=local_data, timeout=10)
                    if r.status_code == 200:
                        update_count += 1
                except Exception as e:
                    print(f"[{datetime.now()}] Error updating user {name}: {e}")
        else:
            new_rows.append(local_data)
        
    if new_rows:
        try:
            r = request_with_auth("post", ATTENDANCE_API_URL, json={"rows": new_rows}, timeout=30)
            if r.status_code in [200, 201]:
                print(f"[{datetime.now()}] Successfully pushed {len(new_rows)} new attendance records.")
        except Exception as e:
            print(f"[{datetime.now()}] Error pushing new attendance: {e}")
            
    if update_count > 0:
        print(f"[{datetime.now()}] Successfully updated {update_count} attendance records.")

def run_catchup():
    print(f"[{datetime.now()}] Running catchup check...")
    try:
        # 1. Fetch all local dates from MongoDB
        local_docs = list(attendance_col.find({}, {"date": 1, "attendance": 1}))
        if not local_docs:
            print("No local attendance found.")
            return

        # 2. Fetch all users map to know user_ids
        user_map = get_users_map()
        if not user_map:
            print("Could not fetch user map for catchup.")
            return

        # 3. Fetch all remote records
        url = f"{ATTENDANCE_API_URL}?page=1&limit=1000000"
        r = request_with_auth("get", url, timeout=30)
        remote_by_date = {}
        if r.status_code == 200:
            records = r.json().get("data", [])
            for row in records:
                row_date = row.get("date")
                if row_date:
                    date_key = row_date.split('T')[0]
                    if date_key not in remote_by_date:
                        remote_by_date[date_key] = []
                    remote_by_date[date_key].append(row)
        else:
            print(f"Failed to fetch remote attendance: {r.status_code}")
            return

        # 4. Check each local date to find if it's incomplete
        incomplete_dates = []
        for doc in local_docs:
            date_str = doc.get("date")
            if not date_str:
                continue
            
            # Count expected/synced users for this date
            local_users = []
            for name, record in doc.get("attendance", {}).items():
                if "history" in record and record["history"]:
                    user_id = user_map.get(name.strip().lower())
                    if user_id:
                        local_users.append(user_id)
            
            remote_users = [row.get("user_id") for row in remote_by_date.get(date_str, []) if row.get("user_id")]
            
            # Check if any local user is missing from remote
            missing = False
            for u_id in local_users:
                if u_id not in remote_users:
                    missing = True
                    break
            
            if missing or len(remote_users) < len(local_users):
                incomplete_dates.append(date_str)

        if not incomplete_dates:
            print("All historical attendance records are fully synced!")
            return

        # Find the earliest incomplete date
        incomplete_dates.sort()
        earliest_date_str = incomplete_dates[0]
        print(f"[{datetime.now()}] Earliest incomplete date found: {earliest_date_str}")
        
        # Generate list of dates from earliest_date to today
        start_date = datetime.strptime(earliest_date_str, "%Y-%m-%d")
        end_date = datetime.now()
        
        curr = start_date
        dates_to_sync = []
        while curr <= end_date:
            dates_to_sync.append(curr.strftime("%Y-%m-%d"))
            curr += timedelta(days=1)
            
        print(f"[{datetime.now()}] Syncing {len(dates_to_sync)} dates from {earliest_date_str} to today...")
        for d_str in dates_to_sync:
            print(f"[{datetime.now()}] Syncing date: {d_str}")
            sync_attendance(d_str)
            
        print(f"[{datetime.now()}] Catchup complete!")
    except Exception as e:
        print(f"[{datetime.now()}] Error during catchup: {e}")

if __name__ == "__main__":
    print(f"[{datetime.now()}] Starting live attendance sync service...")
    
    # Authenticate and run catchup on startup
    if authenticate_session():
        run_catchup()
        
    while True:
        try:
            sync_attendance()
        except Exception as e:
            print(f"[{datetime.now()}] Exception in main loop: {e}")
        time.sleep(10) # 10 seconds for nearly instant sync
