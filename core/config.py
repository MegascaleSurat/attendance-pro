import os
import sys
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
MODELS_DIR = os.path.join(BASE_DIR, "models")
STATIC_DIR = os.path.join(BASE_DIR, "static")

DB_PATH = os.path.join(DATA_DIR, "mobile_faces.db")
LOG_FILE = os.path.join(DATA_DIR, "mobile_attendance.csv")
AUTO_REPORT_DIR = os.path.join(BASE_DIR, "auto_reports")
ATTENDANCE_IMG_ROOT = os.path.join(BASE_DIR, "attendance")

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(MODELS_DIR, exist_ok=True)
os.makedirs(STATIC_DIR, exist_ok=True)
os.makedirs(AUTO_REPORT_DIR, exist_ok=True)
os.makedirs(ATTENDANCE_IMG_ROOT, exist_ok=True)

# Path to insightface
current_dir = os.path.dirname(BASE_DIR)
env_site_packages = os.path.join(current_dir, "insightface_env", "Lib", "site-packages")
if os.path.exists(env_site_packages):
    sys.path.append(env_site_packages)
    nvidia_libs = [
        os.path.join(env_site_packages, "nvidia", "cudnn", "bin"),
        os.path.join(env_site_packages, "nvidia", "cublas", "bin"),
        os.path.join(env_site_packages, "nvidia", "cuda_runtime", "bin"),
    ]
    for lib_path in nvidia_libs:
        if os.path.exists(lib_path):
            try: os.add_dll_directory(lib_path)
            except: pass
