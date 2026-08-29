from pymongo import MongoClient

try:
    mongo_client = MongoClient("mongodb://localhost:27017/", serverSelectionTimeoutMS=2000)
    db = mongo_client["FaceRecognitionSystem"]
    RECOGNITION_THRESHOLD = 0.60
    attendance_col = db["Attendance"]
    recipients_col = db["Recipients"]
    holidays_col = db["Holidays"]
    groups_col = db["Groups"]
    print("MongoDB Connected Successfully.")
except Exception as e:
    print(f"MongoDB Connection Failed: {e}")
    attendance_col = None
    recipients_col = None
    holidays_col = None
    groups_col = None
