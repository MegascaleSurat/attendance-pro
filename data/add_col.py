import sqlite3
import os

db_path = r"C:\project\MobilescanerPro\mobilescaner\data\mobile_faces.db"
conn = sqlite3.connect(db_path)
try:
    conn.execute("ALTER TABLE registered_faces ADD COLUMN group_name TEXT DEFAULT 'Default'")
    conn.commit()
    print("Added group_name column!")
except Exception as e:
    print("Error:", e)
conn.close()
