import sys
import os
sys.path.append(os.path.join("c:\\project\\MobilescanerPro", "mobilescaner"))

from core.time_utils import calculate_work_duration

history = [
    {"time": "09:10:04", "mode": "IN"},
    {"time": "13:04:56", "mode": "LUNCH_IN"},
    {"time": "13:09:14", "mode": "OUT"},
    {"time": "16:11:18", "mode": "IN"},
    {"time": "18:08:05", "mode": "OUT"}
]

record = {
    "history": history,
    "IN": "09:10:04",
    "OUT": "18:08:05"
}
group_rules = {"group_name": "Default", "shift_in": "09:00", "lunch_in": "13:00", "lunch_out": "13:45", "shift_out": "18:00", "expected_hours": 8.25}

w, s, m, parsed, st, ts = calculate_work_duration(history, record, "2026-06-01", return_parsed_times=True, group_rules=group_rules)

from core.time_utils import format_sec
print("Total Work:", format_sec(w))
print("Status:", s)
print("Shift Total:", format_sec(st))
print("Time Short:", format_sec(ts))
