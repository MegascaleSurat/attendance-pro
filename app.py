from flask import Flask
from flask_cors import CORS
from api.routes import bp
import threading
import time

from core.ai_model import reload_brain
from services.background_service import auto_fix_missing_punches_at_night, startup_catchup, check_and_send_missing_punches
from services.report_service import check_and_send_daily_report, process_failed_syncs

app = Flask(__name__)
CORS(app)

app.register_blueprint(bp)

if __name__ == '__main__':
    reload_brain()
    threading.Thread(target=startup_catchup, daemon=True).start()
    threading.Thread(target=auto_fix_missing_punches_at_night, daemon=True).start()
    
    def run_scheduler():
        while True:
            check_and_send_daily_report()
            check_and_send_missing_punches()
            process_failed_syncs()
            time.sleep(600) # Every 10 mins
            
    threading.Thread(target=run_scheduler, daemon=True).start()
    app.run(host='0.0.0.0', port=5050, threaded=True)
