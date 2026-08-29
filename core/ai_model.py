import os
import sqlite3
import pickle
import numpy as np
from insightface.app import FaceAnalysis
import onnxruntime
from core.config import BASE_DIR, DB_PATH, MODELS_DIR

print("Initializing HIGH-SPEED AI Engines...")
providers = [('DmlExecutionProvider', {'device_id': 0}), 'CPUExecutionProvider']
face_app = FaceAnalysis(name='buffalo_s', providers=providers)
face_app.prepare(ctx_id=0, det_size=(640, 640), det_thresh=0.2)

try:
    spoof_v2 = onnxruntime.InferenceSession(os.path.join(MODELS_DIR, "MiniFASNetV2.onnx"), providers=providers)
    spoof_v1 = onnxruntime.InferenceSession(os.path.join(MODELS_DIR, "MiniFASNetV1SE.onnx"), providers=providers)
    spoof_input_name = spoof_v2.get_inputs()[0].name
except Exception as e:
    print(f"⚠️ Anti-Spoof Error: {e}")
    spoof_v2 = spoof_v1 = spoof_input_name = None

state = {
    "known_names": [],
    "known_embeddings": None,
    "last_punch_timestamps": {}
}

def reload_brain():
    names, embs = [], []
    if os.path.exists(DB_PATH):
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute("SELECT name, avg_embedding FROM registered_faces")
            for name, blob in cursor.fetchall():
                if blob: 
                    names.append(name)
                    embs.append(pickle.loads(blob))
            conn.close()
            state["known_names"] = names
            state["known_embeddings"] = np.array(embs) if embs else None
            print(f"AI Brain Updated: {len(names)} faces loaded.")
        except Exception as e: 
            pass
