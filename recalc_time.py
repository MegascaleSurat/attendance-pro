import os
from pymongo import MongoClient
from core.time_utils import get_enhanced_record

client = MongoClient('mongodb://localhost:27017/')
db = client['FaceRecognitionSystem']
attendance_col = db['Attendance']

def recalculate_day(date_str):
    day_data = attendance_col.find_one({"date": date_str})
    if not day_data or "attendance" not in day_data:
        print(f"No data for {date_str}")
        return

    print(f"--- Recalculating {date_str} ---")
    updates = 0
    for name, record in day_data["attendance"].items():
        if "history" not in record:
            continue
            
        enhanced = get_enhanced_record(name, date_str, record)
        
        # Check if total changed
        old_total = record.get("total_work", "00:00:00")
        new_total = enhanced.get("total_work", "00:00:00")
        
        if old_total != new_total:
            print(f"{name}: {old_total} -> {new_total}")
            # Update DB
            attendance_col.update_one(
                {"date": date_str},
                {"$set": {
                    f"attendance.{name}.total_work": new_total,
                    f"attendance.{name}.total_work_live": enhanced.get("total_work_live", new_total),
                    f"attendance.{name}.status_type": enhanced.get("status_type", record.get("status_type"))
                }}
            )
            updates += 1
            
    print(f"Updated {updates} records for {date_str}.")

if __name__ == "__main__":
    recalculate_day("2026-06-01")
    recalculate_day("2026-06-02")
