import sqlite3
from pymongo import MongoClient
import sys

sys.path.append(r'C:\project\MobilescanerPro\mobilescaner')
from core.config import DB_PATH

c = MongoClient('mongodb://localhost:27017/')
db = c['FaceRecognitionSystem']

# 1. Get employees and their groups
conn = sqlite3.connect(DB_PATH)
rows = conn.execute("SELECT name, group_name FROM registered_faces").fetchall()
conn.close()

emps = {r[0].strip(): r[1] for r in rows if r[1] != 'Default'}

# 2. Get group rules
groups = {g['group_name']: g for g in db['Groups'].find()}

found = False
for doc in db['Attendance'].find().sort('date', -1):
    for name, record in doc.get('attendance', {}).items():
        name = name.strip()
        if name in emps:
            g_name = emps[name]
            g_rules = groups.get(g_name, {})
            status = record.get('status_type')
            if status == 'Overtime':
                print(f"Date: {doc['date']}")
                print(f"Employee: {name} (Assigned Group: {g_name})")
                print(f"Group Expected Hours: {g_rules.get('expected_hours')} hours")
                print(f"Employee's Actual Total Work: {record.get('total_work')}")
                print(f"Calculated Status: {status}")
                print("-" * 30)
                found = True
                break
    if found:
        break
