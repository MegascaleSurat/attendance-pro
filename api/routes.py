import os
import cv2
import time
import base64
import sqlite3
import pickle
import json
import smtplib
import numpy as np
import threading
from datetime import datetime, timedelta
from flask import Blueprint, render_template_string, request, jsonify, send_from_directory
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders

from core.config import BASE_DIR, DB_PATH, LOG_FILE, AUTO_REPORT_DIR, ATTENDANCE_IMG_ROOT, STATIC_DIR, DATA_DIR
from core.database import attendance_col, recipients_col, holidays_col, groups_col
import core.ai_model as ai
from core.time_utils import to_sec, format_sec, calculate_work_duration, get_enhanced_record
from services.report_service import sync_test, check_and_send_daily_report
import live_external_sync

bp = Blueprint('api', __name__)

mobile_dir = STATIC_DIR

TERMINAL_UI = """
<!DOCTYPE html><html><head><meta charset="UTF-8"><title>VibeID • Smart Kiosk</title><meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no"><link href="https://fonts.googleapis.com/css2?family=Outfit:wght@400;700;800&display=swap" rel="stylesheet"><style>
:root { --bg: #f0f4f8; --primary: #4338ca; --secondary: #0ea5e9; --accent: #10b981; --danger: #f43f5e; --text: #1e293b; --clay-shadow: 12px 12px 24px #d1d9e6, -12px -12px 24px #ffffff; --clay-inset: inset 4px 4px 8px rgba(0,0,0,0.02), inset -4px -4px 8px rgba(255,255,255,0.8); }
* { margin:0; padding:0; box-sizing:border-box; font-family:'Outfit',sans-serif; }
body { background:var(--bg); color:var(--text); height:100dvh; display:flex; flex-direction:column; overflow:hidden; }
.main { flex:1; display:flex; flex-direction:column; justify-content:space-evenly; padding:20px; }
.clock-card { background:#fff; border-radius:35px; padding:30px; text-align:center; box-shadow:var(--clay-shadow); }
#time { font-size:68px; font-weight:800; color:var(--text); } #time span { font-size:20px; color:var(--primary); margin-left:5px; }
.grid { display:grid; grid-template-columns:1fr 1fr; gap:20px; }
.tile { background:#fff; border-radius:30px; padding:25px; text-align:center; box-shadow:var(--clay-shadow); cursor:pointer; }
.tile:active { transform:scale(0.95); }
.tile-icon { width:50px; height:50px; margin:0 auto 10px; display:flex; align-items:center; justify-content:center; border-radius:15px; background:#f8fafc; box-shadow:var(--clay-inset); }
.tile-title { font-weight:800; font-size:16px; }
#cameraContainer { position:fixed; inset:0; z-index:100; background:#fff; display:none; flex-direction:column; }
#video { width:100%; height:100%; object-fit:cover; transform:scaleX(-1); }
.controls { position:absolute; bottom:40px; width:100%; display:flex; flex-direction:column; align-items:center; gap:20px; }
#status { padding:15px 30px; background:#fff; border-radius:50px; font-weight:800; box-shadow:var(--clay-shadow); color:var(--primary); }
.close { width:60px; height:60px; background:#fff; border-radius:50%; display:flex; align-items:center; justify-content:center; box-shadow:var(--clay-shadow); }
#admin { position:fixed; inset:0; background:rgba(240,244,248,0.95); display:none; align-items:center; justify-content:center; z-index:200; padding:20px; }
.card { background:#fff; padding:40px; border-radius:40px; width:100%; max-width:400px; text-align:center; box-shadow:var(--clay-shadow); }
input { width:100%; padding:20px; border-radius:20px; border:none; background:#f1f5f9; box-shadow:var(--clay-inset); font-size:18px; margin:20px 0; text-align:center; outline:none; }
.btn { width:100%; padding:20px; background:var(--primary); color:#fff; border:none; border-radius:20px; font-weight:800; cursor:pointer; }
</style></head><body>
<div style="padding:20px 20px 0;display:flex;justify-content:flex-end;"><div onclick="openAdmin()" style="width:40px;height:40px;background:#fff;border-radius:12px;display:flex;align-items:center;justify-content:center;box-shadow:var(--clay-shadow);"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#64748b" stroke-width="2.5"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg></div></div>
<div class="main"><div class="clock-card"><div id="time">00:00<span>PM</span></div><div id="date" style="color:#64748b;margin-top:10px;font-weight:700;">WELCOME</div></div><div class="grid">
<div class="tile" onclick="setMode('IN')"><div class="tile-icon" style="color:var(--primary);"><svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3"><path d="M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4M10 17l5-5-5-5M13.8 12H3"/></svg></div><div class="tile-title">Check In</div></div>
<div class="tile" onclick="setMode('OUT')"><div class="tile-icon" style="color:var(--secondary);"><svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M19.8 12H9"/></svg></div><div class="tile-title">Check Out</div></div>
<div class="tile" onclick="setMode('LUNCH_IN')"><div class="tile-icon" style="color:#f59e0b;"><svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3"><path d="M3 2v7c0 1.1.9 2 2 2h4a2 2 0 0 0 2-2V2M7 2v20M21 15V2a5 5 0 0 0-5 5v6c0 1.1.9 2 2 2h3Z"/></svg></div><div class="tile-title">Lunch In</div></div>
<div class="tile" onclick="setMode('LUNCH_OUT')"><div class="tile-icon" style="color:#ec4899;"><svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg></div><div class="tile-title">Lunch Out</div></div>
</div></div>
<div id="admin"><div class="card"><h2>Enroll Face</h2><input type="text" id="name" placeholder="Full Name"><button class="btn" onclick="startReg()">Begin Scan</button><p onclick="closeAdmin()" style="margin-top:20px;color:var(--danger);cursor:pointer;">Cancel</p></div></div>
<div id="cameraContainer"><video id="video" autoplay playsinline muted></video><div class="controls"><div id="status">Ready...</div><div class="close" onclick="closeCam()"><svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#f43f5e" stroke-width="3.5"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg></div></div></div>
<script>
function updateClock() { const now = new Date(); let h=now.getHours(), m=now.getMinutes(), ap=h>=12?'PM':'AM'; h=h%12||12; m=m<10?'0'+m:m; document.getElementById('time').innerHTML=`${h}:${m}<span>${ap}</span>`; document.getElementById('date').innerText=now.toLocaleDateString('en-US',{weekday:'long',month:'long',day:'numeric'}); } setInterval(updateClock,1000); updateClock();
let isCam=false, proc=false, mode='IN', kMode='scan', stream=null; const video=document.getElementById('video'), stat=document.getElementById('status');
function speak(t) { window.speechSynthesis.speak(new SpeechSynthesisUtterance(t)); }
async function startCam() {
    try {
        if (stream) stream.getTracks().forEach(t => t.stop());
        stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "user" } });
        video.srcObject = stream;
        await new Promise((resolve) => {
            const onReady = () => {
                video.removeEventListener('loadedmetadata', onReady);
                resolve();
            };
            video.addEventListener('loadedmetadata', onReady, { once: true });
            video.play().catch(() => {});
            if (video.readyState >= 2 && video.videoWidth > 0 && video.videoHeight > 0) resolve();
        });
        if (video.videoWidth > 0 && video.videoHeight > 0) {
            stat.innerText = "Ready...";
        }
    } catch (e) {
        stat.innerText = "Camera Error";
    }
}
function setMode(m) { mode=m; kMode='scan'; isCam=true; document.getElementById('cameraContainer').style.display='flex'; startCam(); }
function closeCam() { isCam=false; document.getElementById('cameraContainer').style.display='none'; if(stream) stream.getTracks().forEach(t=>t.stop()); }
function openAdmin() { document.getElementById('admin').style.display='flex'; }
function closeAdmin() { document.getElementById('admin').style.display='none'; }
function startReg() { if(!document.getElementById('name').value) return; closeAdmin(); kMode='register'; isCam=true; document.getElementById('cameraContainer').style.display='flex'; startCam(); setTimeout(()=>action('register'),2000); }
async function action(type) {
    if(!isCam || proc) return;
    if (!video || video.readyState < 2 || !video.videoWidth || !video.videoHeight) {
        stat.innerText = "Camera not ready";
        return;
    }
    proc=true; const canvas=document.createElement('canvas'); canvas.width=video.videoWidth; canvas.height=video.videoHeight; canvas.getContext('2d').drawImage(video,0,0);
    try { const res=await fetch('/process',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({type,name:document.getElementById('name').value,mode,image:canvas.toDataURL('image/jpeg',0.5)})}); const data=await res.json(); stat.innerText=data.message; if(data.success) { speak(data.message); setTimeout(closeCam,2000); } } catch(e) { stat.innerText="Error"; } proc=false;
}
setInterval(()=>{ if(isCam && !proc && kMode==='scan') action('scan'); }, 2000);
</script></body></html>
"""

@bp.route('/')
def index(): return render_template_string(TERMINAL_UI)

@bp.route('/manifest.json')
def manifest(): return send_from_directory(mobile_dir, 'manifest.json')

@bp.route('/service-worker.js')
def service_worker(): return send_from_directory(mobile_dir, 'service-worker.js')

@bp.route('/get_reports')
def get_reports():
    date_q = request.args.get('date', datetime.now().strftime('%Y-%m-%d'))
    conn = sqlite3.connect(DB_PATH)
    employees = {r[0].strip(): {"reg_date": r[1], "group_name": r[2] if len(r)>2 else "Default", "is_active": r[3], "leave_date": r[4]} for r in conn.execute("SELECT name, registration_date, group_name, is_active, leave_date FROM registered_faces")}
    all_groups = {g['group_name']: g for g in groups_col.find()}
    conn.close()
    names = list(employees.keys())
    data = attendance_col.find_one({"date": date_q}); raw_att = data.get("attendance", {}) if data else {}
    
    # Merge duplicates and trigger deep cleanup
    att = {}
    needs_db_cleanup = False
    for k, v in raw_att.items():
        name = k.strip()
        if k != name: needs_db_cleanup = True
        if name not in att: att[name] = v
        else:
            needs_db_cleanup = True
            att[name]['history'] = sorted(att[name].get('history', []) + v.get('history', []), key=lambda x: x['time'])
            for field in ['IN', 'LUNCH_IN', 'LUNCH_OUT', 'OUT']:
                if v.get(field):
                    if field == 'IN' or field == 'LUNCH_IN':
                        if not att[name].get(field) or v[field] < att[name][field]: att[name][field] = v[field]
                    else:
                        if not att[name].get(field) or v[field] > att[name][field]: att[name][field] = v[field]

    today_str = datetime.now().strftime('%Y-%m-%d')
    records = {}
    for name in names:
        name = name.strip()
        emp_data = employees.get(name, {})
        reg_date = emp_data.get('reg_date')
        emp_group = emp_data.get('group_name', 'Default')
        
        saved_rules = att.get(name, {}).get("group_rules") if name in att else None
        if date_q < today_str and saved_rules:
            if "_id" in saved_rules:
                saved_rules = {k: v for k, v in saved_rules.items() if k != "_id"}
            group_rules = saved_rules
        else:
            group_rules = all_groups.get(emp_group) or all_groups.get('Default')
            if group_rules and "_id" in group_rules:
                group_rules = {k: v for k, v in group_rules.items() if k != "_id"}
        
        is_active = emp_data.get('is_active', 1)
        leave_date = emp_data.get('leave_date')
        
        # If the queried date is in a subsequent month after they left, hide them completely
        if not is_active and leave_date:
            try:
                ld_dt = datetime.strptime(leave_date, '%Y-%m-%d')
                dq_dt = datetime.strptime(date_q, '%Y-%m-%d')
                if (dq_dt.year > ld_dt.year) or (dq_dt.year == ld_dt.year and dq_dt.month > ld_dt.month):
                    continue
            except:
                pass


        # If the queried date is before registration date, mark as "-" (not registered)
        if reg_date and date_q < reg_date:
            records[name] = {
                "name": name, "status_type": "-", "IN": "-", "OUT": "-",
                "LUNCH_IN": "-", "LUNCH_OUT": "-", "total_work": "00:00:00",
                "history": [], "reason": "Not Registered",
                "shift_in": group_rules.get("shift_in", "09:00") if group_rules else "09:00",
                "group_rules": group_rules
            }
            continue

        # If employee is inactive and it's on/after their leave date, and has no attendance today, mark as Disabled
        if not is_active and leave_date and date_q >= leave_date and name not in att:
            records[name] = {
                "name": name, "status_type": "Disabled", "IN": "-", "OUT": "-",
                "LUNCH_IN": "-", "LUNCH_OUT": "-", "total_work": "00:00:00",
                "history": [], "reason": "No longer with company",
                "shift_in": group_rules.get("shift_in", "09:00") if group_rules else "09:00",
                "group_rules": group_rules
            }
            continue

        if name in att:
            records[name] = get_enhanced_record(name, date_q, att[name], group_rules=group_rules)
            
            # If the employee is inactive on this date, always override to Disabled
            if not is_active and leave_date and date_q >= leave_date:
                records[name]['status_type'] = 'Disabled'
                records[name]['IN'] = '-'
                records[name]['OUT'] = '-'
                records[name]['LUNCH_IN'] = '-'
                records[name]['LUNCH_OUT'] = '-'
                records[name]['total_work'] = '00:00:00'
                records[name]['total_work_live'] = '00:00:00'
                records[name]['time_short'] = ''
                
            # Sync back to DB if any computed field is stale or missing (backfills new fields automatically)
            needs_sync = (
                records[name]['total_work'] != att[name].get('total_work') or
                records[name]['status_type'] != att[name].get('status_type') or
                'group_rules' not in att[name] or
                'shift_total' not in att[name] or
                'time_short' not in att[name] or
                'total_work_live' not in att[name]
            )
            if needs_sync:
                attendance_col.update_one({"date": date_q}, {"$set": {f"attendance.{name}": records[name]}})
        else: 
            # Determine status if Sunday or Holiday
            dt = datetime.strptime(date_q, '%Y-%m-%d')
            is_sunday = dt.weekday() == 6
            is_holiday = holidays_col.find_one({"date": date_q}) if holidays_col is not None else None
            
            if is_holiday: status = "Holiday"
            elif is_sunday: status = "Sunday"
            else: status = "Absent"
            
            records[name] = {
                "name": name, "status_type": status, "history": [],
                "shift_in": group_rules.get("shift_in", "09:00") if group_rules else "09:00",
                "group_rules": group_rules
            }
            # Automatically add the record to MongoDB so it's physically present
            attendance_col.update_one({"date": date_q}, {"$set": {f"attendance.{name}": records[name]}}, upsert=True)
    
    if needs_db_cleanup:
        attendance_col.update_one({"date": date_q}, {"$set": {"attendance": att}})

    return jsonify({"success":True, "records": records})

@bp.route('/get_employee_history')
def get_employee_history():
    name = request.args.get('name', '').strip()
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    if not name: return jsonify({"success": False, "message": "Name required"})
    
    # Generate all dates in the range
    start_dt = datetime.strptime(start_date, '%Y-%m-%d')
    end_dt = datetime.strptime(end_date, '%Y-%m-%d')
    delta = end_dt - start_dt
    
    all_dates = [(start_dt + timedelta(days=i)).strftime('%Y-%m-%d') for i in range(delta.days + 1)]
    all_dates.sort(reverse=True)
    
    # Fetch existing docs once
    existing_docs = {d['date']: d for d in attendance_col.find({"date": {"$gte": start_date, "$lte": end_date}})}
    
    # Get registration date for the employee
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute("SELECT registration_date, group_name, is_active, leave_date FROM registered_faces WHERE TRIM(name) = ?", (name.strip(),)).fetchone()
    conn.close()
    reg_date = row[0] if row else None
    emp_group = row[1] if row and len(row)>1 else 'Default'
    is_active = row[2] if row and len(row)>2 else 1
    leave_date = row[3] if row and len(row)>3 else None
    today_str = datetime.now().strftime('%Y-%m-%d')
    live_group_rules = groups_col.find_one({"group_name": emp_group}) or groups_col.find_one({"group_name": "Default"})
    if live_group_rules and "_id" in live_group_rules:
        live_group_rules = {k: v for k, v in live_group_rules.items() if k != "_id"}
    
    history = []
    for date_str in all_dates:
        doc = existing_docs.get(date_str)
        att_data = None
        if doc:
            att_data = doc['attendance'].get(name) or doc['attendance'].get(name + " ")
            
        date_rules = None
        if date_str < today_str and att_data and "group_rules" in att_data:
            date_rules = att_data.get("group_rules")
            if date_rules and "_id" in date_rules:
                date_rules = {k: v for k, v in date_rules.items() if k != "_id"}
        
        if not date_rules:
            date_rules = live_group_rules

        if reg_date and date_str < reg_date:
            history.append({
                "date": date_str, "IN": "-", "OUT": "-", "LUNCH_IN": "-", "LUNCH_OUT": "-", 
                "status_type": "Not Registered", "total_work": "00:00:00", "reason": "",
                "shift_in": date_rules.get("shift_in", "09:00") if date_rules else "09:00",
                "group_rules": date_rules
            })
            continue

        if not is_active and leave_date and date_str >= leave_date:
            history.append({
                "date": date_str, "IN": "-", "OUT": "-", "LUNCH_IN": "-", "LUNCH_OUT": "-", 
                "status_type": "Disabled", "total_work": "00:00:00", "reason": "No longer with company",
                "shift_in": date_rules.get("shift_in", "09:00") if date_rules else "09:00",
                "group_rules": date_rules
            })
            continue
            
        if att_data:
            enhanced = get_enhanced_record(name, date_str, att_data, group_rules=date_rules)
        else:
            dt = datetime.strptime(date_str, '%Y-%m-%d')
            is_sunday = dt.weekday() == 6
            is_holiday = holidays_col.find_one({"date": date_str}) if holidays_col is not None else None
            
            if is_holiday: status = "Holiday"
            elif is_sunday: status = "Sunday"
            else: status = "Absent"
            
            # Return a complete structure for consistency
            enhanced = {
                "IN": "-", "OUT": "-", "LUNCH_IN": "-", "LUNCH_OUT": "-", 
                "status_type": status, "total_work": "00:00:00", "reason": "",
                "shift_in": date_rules.get("shift_in", "09:00") if date_rules else "09:00",
                "group_rules": date_rules
            }
        
        enhanced['date'] = date_str
        history.append(enhanced)
            
    return jsonify({"success": True, "history": history})

@bp.route('/process', methods=['POST'])
def process():
    data = request.get_json(silent=True) or {}
    action_type = data.get('type')
    image_data = data.get('image')

    if not isinstance(image_data, str) or not image_data.strip():
        return jsonify({"success": False, "message": "No image sent"}), 400
    if ',' not in image_data:
        return jsonify({"success": False, "message": "No image sent"}), 400

    try:
        payload = image_data.split(',', 1)[1]
        if not payload.strip():
            return jsonify({"success": False, "message": "No image sent"}), 400

        img_bytes = base64.b64decode(payload, validate=True)
        if not img_bytes:
            return jsonify({"success": False, "message": "No image sent"}), 400

        frame = cv2.imdecode(np.frombuffer(img_bytes, np.uint8), cv2.IMREAD_COLOR)
        if frame is None or frame.size == 0:
            return jsonify({"success": False, "message": "Invalid image data"}), 400
    except Exception:
        return jsonify({"success": False, "message": "Invalid image data"}), 400

    faces = ai.face_app.get(frame)
    if not faces: return jsonify({"success": False, "message": "No Face Found"})
    face = sorted(faces, key=lambda x: (x.bbox[2]-x.bbox[0])*(x.bbox[3]-x.bbox[1]), reverse=True)[0]
    
    if ai.spoof_v2 and ai.spoof_v1:
        try:
            x1, y1, x2, y2 = map(int, face.bbox); w, h = x2-x1, y2-y1; cx, cy = x1+w//2, y1+h//2
            def get_p(model, scale):
                side = int(max(w, h) * (scale / 2.0)); nx1, ny1 = max(0, cx-side), max(0, cy-side); nx2, ny2 = min(frame.shape[1], cx+side), min(frame.shape[0], cy+side)
                blob = cv2.resize(frame[ny1:ny2, nx1:nx2], (80, 80)).astype(np.float32); blob = np.expand_dims(blob.transpose(2, 0, 1), axis=0)
                out = model.run(None, {ai.spoof_input_name: blob})[0]; exp = np.exp(out[0] - np.max(out[0])); return exp / exp.sum()
            p27, p40 = get_p(ai.spoof_v2, 2.7), get_p(ai.spoof_v1, 4.0)
            print(f"🔍 [LIVENESS] 2.7x: {p27[1]:.4f} | 4.0x: {p40[1]:.4f}")
            if p27[1] < 0.7 or p40[1] < 0.7:
                print(f"❌ [SPOOF REJECTED] Low scores: {p27[1]:.4f}, {p40[1]:.4f}")
                return jsonify({"success": False, "message": "Spoof Detected"})
        except: pass

    if action_type == 'register':
        name = data.get('name', '').strip()
        today_date = datetime.now().strftime('%Y-%m-%d')
        conn = sqlite3.connect(DB_PATH)
        conn.execute("INSERT OR REPLACE INTO registered_faces (name, avg_embedding, registration_date) VALUES (?, ?, ?)", (name.strip(), pickle.dumps(face.normed_embedding), today_date))
        conn.commit()
        conn.close()
        ai.reload_brain(); return jsonify({"success": True, "message": f"Registered {name}"})
    
    if ai.state["known_embeddings"] is None or len(ai.state["known_embeddings"]) == 0:
        return jsonify({"success": False, "message": "No Registered Faces Found"})

    scores = np.dot(ai.state["known_embeddings"], face.normed_embedding)
    best = np.argmax(scores)
    if scores[best] > 0.60:
        match = ai.state["known_names"][best].strip(); now = time.time()
        if now - ai.state["last_punch_timestamps"].get(match, 0) < 10: return jsonify({"success": False, "message": "Already Scanned"})
        ai.state["last_punch_timestamps"][match] = now
        
        mode, today, t_str = data.get('mode', 'IN'), datetime.now().strftime('%Y-%m-%d'), datetime.now().strftime('%H:%M:%S')
        day_data = attendance_col.find_one({"date": today})
        rec = day_data.get("attendance", {}).get(match, {}) if day_data else {}

        upd = {"$set": {f"attendance.{match}.name": match}, "$push": {f"attendance.{match}.history": {"time": t_str, "mode": mode}}}
        attendance_col.update_one({"date": today}, upd, upsert=True)
        rec = attendance_col.find_one({"date": today})['attendance'][match]
        
        # Calculate real work duration and extract the perfectly deduped times
        conn_proc = sqlite3.connect(DB_PATH)
        row_proc = conn_proc.execute("SELECT group_name FROM registered_faces WHERE TRIM(name) = ?", (match.strip(),)).fetchone()
        conn_proc.close()
        emp_group = row_proc[0] if row_proc and len(row_proc)>0 else 'Default'
        
        saved_rules = rec.get("group_rules")
        if saved_rules:
            if "_id" in saved_rules:
                saved_rules = {k: v for k, v in saved_rules.items() if k != "_id"}
            group_rules = saved_rules
        else:
            group_rules = groups_col.find_one({"group_name": emp_group}) or groups_col.find_one({"group_name": "Default"})
            if group_rules and "_id" in group_rules:
                group_rules = {k: v for k, v in group_rules.items() if k != "_id"}

        w, s, m, parsed, shift_total_sec, time_short_sec = calculate_work_duration(rec.get('history', []), rec, today, return_parsed_times=True, group_rules=group_rules)
        total_work_str = f"{w//3600:02d}:{(w%3600)//60:02d}:{w%60:02d}"
        
        # Sync the full computed record back to MongoDB so DB always matches the UI
        sync_upd = {
            f"attendance.{match}.IN":           parsed.get('IN'),
            f"attendance.{match}.OUT":          parsed.get('OUT'),
            f"attendance.{match}.LUNCH_IN":     parsed.get('LUNCH_IN'),
            f"attendance.{match}.LUNCH_OUT":    parsed.get('LUNCH_OUT'),
            f"attendance.{match}.total_work":      total_work_str,
            f"attendance.{match}.total_work_live": total_work_str,
            f"attendance.{match}.status_type":  s,
            f"attendance.{match}.missing_info": m,
            f"attendance.{match}.shift_total":  format_sec(shift_total_sec),
            f"attendance.{match}.time_short":   format_sec(time_short_sec) if time_short_sec > 0 else "",
            f"attendance.{match}.group_rules":  group_rules,
            f"attendance.{match}.shift_in":     group_rules.get("shift_in", "09:00") if group_rules else "09:00",
            f"attendance.{match}.source":       "Mobile Scanner"
        }
        attendance_col.update_one({"date": today}, {"$set": sync_upd})
        
        # Correctly call sync_test asynchronously after w and s are calculated
        raw_base64 = data['image'].split(',')[1] if 'image' in data and ',' in data['image'] else None
        filename = f"{t_str.replace(':','-')}_{match}_{mode}.jpg"
        
        threading.Thread(
            target=sync_test,
            args=(match, mode, t_str, today, total_work_str, s, raw_base64, filename),
            daemon=True
        ).start()
        
        threading.Thread(target=live_external_sync.sync_attendance, args=(today,), daemon=True).start()
        
        # Save proof photo
        try:
            path = os.path.join(ATTENDANCE_IMG_ROOT, today); os.makedirs(path, exist_ok=True)
            cv2.imwrite(os.path.join(path, f"{t_str.replace(':','-')}_{match}_{mode}.jpg"), frame)
        except: pass
        
        # CSV log
        try:
            with open(LOG_FILE, 'a') as f: f.write(f"{today},{t_str},{match},{mode}\n")
        except: pass
        
        if mode == 'OUT': threading.Thread(target=check_and_send_daily_report, daemon=True).start()
        # Voice alert logic for different punch modes
        if mode == 'IN':
            msg = f"Welcome {match}, checked in successfully."
        elif mode == 'OUT':
            msg = f"Goodbye {match}, checked out successfully."
        elif mode == 'LUNCH_IN':
            msg = f"Lunch break started for {match}."
        elif mode == 'LUNCH_OUT':
            msg = f"Welcome back {match}, lunch break ended."
        else:
            msg = f"{match} !"
        return jsonify({"success": True, "message": msg, "voice": True})
    return jsonify({"success": False, "message": "Unknown Face"})

@bp.route('/update_attendance', methods=['POST'])
def update_attendance():
    data = request.json
    name, date_query, updates = data.get('name'), data.get('date'), data.get('updates', {})
    new_name = data.get('newName', '').strip()
    
    day_data = attendance_col.find_one({"date": date_query})
    if not day_data:
        attendance_col.insert_one({"date": date_query, "attendance": {}})
        day_data = {"date": date_query, "attendance": {}}
    
    record = day_data.get("attendance", {}).get(name, {})
    if not record:
        # If record doesn't exist, initialize a blank one instead of erroring
        record = {"name": name, "history": [], "status_type": "Absent"}
    
    # Access Control: HR cannot edit timings
    if data.get('role') == 'hr':
        for k in ['IN', 'OUT', 'LUNCH_IN', 'LUNCH_OUT']:
            if k in updates and updates[k] != record.get(k, ''):
                return jsonify({"success": False, "message": "HR cannot edit timings"})

    # Handle Name Change (Bulk update for all dates and SQLite)
    if new_name and new_name != name:
        try:
            # 1. Update SQLite
            conn = sqlite3.connect(DB_PATH)
            conn.execute("UPDATE registered_faces SET name = ? WHERE TRIM(name) = ?", (new_name.strip(), name.strip()))
            conn.commit()
            conn.close()
            ai.reload_brain()
            
            # 2. Update all MongoDB documents
            # Find all docs where the old name exists
            docs_to_update = list(attendance_col.find({f"attendance.{name}": {"$exists": True}}))
            for doc in docs_to_update:
                att_entry = doc['attendance'].get(name)
                if att_entry:
                    att_entry['name'] = new_name
                    attendance_col.update_one(
                        {"_id": doc["_id"]}, 
                        {
                            "$unset": {f"attendance.{name}": ""},
                            "$set": {f"attendance.{new_name}": att_entry}
                        }
                    )
            
            # Update local name variable for the rest of the current update logic
            name = new_name
        except Exception as e:
            print(f"Error during bulk name update: {e}")
            return jsonify({"success": False, "message": f"Name update failed: {e}"})

    # Update individual fields for the SPECIFIC date requested
    day_data = attendance_col.find_one({"date": date_query})
    if day_data:
        record = day_data.get("attendance", {}).get(name, {})
        if not record:
            record = {"name": name, "history": [], "status_type": "Absent"}
        
        for k, v in updates.items(): record[k] = v
        
        # Rebuild history list from the manually edited timing fields
        new_hist = []
        if record.get('IN') and record['IN'] not in ['-', '--:--:--', '']:
            new_hist.append({"time": record['IN'], "mode": "IN"})
        if record.get('LUNCH_IN') and record['LUNCH_IN'] not in ['-', '--:--:--', '']:
            new_hist.append({"time": record['LUNCH_IN'], "mode": "LUNCH_IN"})
        if record.get('LUNCH_OUT') and record['LUNCH_OUT'] not in ['-', '--:--:--', '']:
            new_hist.append({"time": record['LUNCH_OUT'], "mode": "LUNCH_OUT"})
        if record.get('OUT') and record['OUT'] not in ['-', '--:--:--', '']:
            new_hist.append({"time": record['OUT'], "mode": "OUT"})
            
        try:
            new_hist.sort(key=lambda x: x['time'])
        except:
            pass
            
        record['history'] = new_hist
        
        today_str = datetime.now().strftime('%Y-%m-%d')
        saved_rules = record.get("group_rules")
        if date_query < today_str and saved_rules:
            if "_id" in saved_rules:
                saved_rules = {k: v for k, v in saved_rules.items() if k != "_id"}
            group_rules = saved_rules
        else:
            conn_upd = sqlite3.connect(DB_PATH)
            row_upd = conn_upd.execute("SELECT group_name FROM registered_faces WHERE TRIM(name) = ?", (name.strip(),)).fetchone()
            conn_upd.close()
            emp_group = row_upd[0] if row_upd and len(row_upd)>0 else 'Default'
            group_rules = groups_col.find_one({"group_name": emp_group}) or groups_col.find_one({"group_name": "Default"})
            if group_rules and "_id" in group_rules:
                group_rules = {k: v for k, v in group_rules.items() if k != "_id"}

        enhanced = get_enhanced_record(name, date_query, record, group_rules=group_rules)
        
        # Respect manual status overrides: these are set when no biometric punch exists
        MANUAL_STATUS_TYPES = ('On Leave', 'Absent', 'Remote Work', 'Out of Office')
        if 'status_type' in updates and updates['status_type'] in MANUAL_STATUS_TYPES and (not record.get('IN') or record['IN'] in ['-', '--:--:--', '']):
            enhanced['status_type'] = updates['status_type']
            if updates['status_type'] in ('Remote Work', 'Out of Office', 'On Leave'):
                enhanced['manual_status'] = updates['status_type']   # persists through recalc
            else:
                enhanced.pop('manual_status', None)   # clear override when set back to Absent
            
        enhanced['source'] = 'Frontend Edit'
        attendance_col.update_one({"date": date_query}, {"$set": {f"attendance.{name}": enhanced}})

    threading.Thread(target=check_and_send_daily_report, daemon=True).start()
    threading.Thread(target=live_external_sync.sync_attendance, args=(date_query,), daemon=True).start()
    return jsonify({"success": True, "message": "Updated Successfully"})

@bp.route('/get_employee_stats')
def get_employee_stats():
    name = request.args.get('name', '').strip()
    month = request.args.get('month')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    query = {}
    if start_date and end_date:
        query["date"] = {"$gte": start_date, "$lte": end_date}
    elif month:
        query["date"] = {"$regex": f"^{month}"}
    else:
        # Default to current month if nothing provided
        query["date"] = {"$regex": f"^{datetime.now().strftime('%Y-%m')}"}
    
    cursor = list(attendance_col.find(query))
    
    # Get registration date for the employee
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute("SELECT registration_date, group_name, is_active, leave_date FROM registered_faces WHERE TRIM(name) = ?", (name.strip(),)).fetchone()
    conn.close()
    reg_date = row[0] if row else None
    emp_group = row[1] if row and len(row)>1 else 'Default'
    is_active = row[2] if row and len(row)>2 else 1
    leave_date = row[3] if row and len(row)>3 else None
    today_str = datetime.now().strftime('%Y-%m-%d')
    live_group_rules = groups_col.find_one({"group_name": emp_group}) or groups_col.find_one({"group_name": "Default"})
    if live_group_rules and "_id" in live_group_rules:
        live_group_rules = {k: v for k, v in live_group_rules.items() if k != "_id"}
    
    total_sec = 0
    present_dates = set()
    all_dates = set()  # Track all dates seen in cursor BEFORE exhaustion
    overtime_days = 0
    early_exit_days = 0
    short_leave_days = 0
    half_day_days = 0
    late_arrival_days = 0
    missing_punch_days = 0
    expected_work_sec = 0
    from core.time_utils import parse_expected_hours
    
    for doc in cursor:
        doc_date = doc['date']
        if reg_date and doc_date < reg_date:
            continue
        
        att_data = doc.get("attendance", {}).get(name) or doc.get("attendance", {}).get(name + " ")
        
        if not is_active and leave_date and doc_date >= leave_date:
            continue
            
        all_dates.add(doc_date)  # Collect BEFORE cursor exhaustion
            
        dt = datetime.strptime(doc_date, '%Y-%m-%d')
        is_sunday = dt.weekday() == 6
        is_holiday = holidays_col.find_one({"date": doc_date}) if holidays_col is not None else None
        date_rules = None
        if att_data and doc_date < today_str and "group_rules" in att_data:
            date_rules = att_data.get("group_rules")
            if date_rules and "_id" in date_rules:
                date_rules = {k: v for k, v in date_rules.items() if k != "_id"}
        
        if not date_rules:
            date_rules = live_group_rules

        if not is_sunday and not is_holiday:
            expected_hrs = parse_expected_hours(date_rules.get("expected_hours", 8))
            expected_work_sec += expected_hrs * 3600

        if att_data:
            enhanced = get_enhanced_record(name, doc_date, att_data, group_rules=date_rules)
            status = enhanced.get("status_type", "Absent")
            if status not in ["Absent", "Sunday", "Holiday", "Not Registered", "-"]:
                present_dates.add(doc_date)
            total_sec += to_sec(enhanced.get("total_work", "00:00:00"))
            if status == "Overtime":
                overtime_days += 1
            elif status == "Early Exit":
                early_exit_days += 1
            elif status == "Short Leave":
                short_leave_days += 1
            elif status == "Half Day":
                half_day_days += 1
            elif status == "Late Arrival":
                late_arrival_days += 1
            elif status == "Missing Punch":
                missing_punch_days += 1

    expected_work_sec = int(expected_work_sec)
    # Use all_dates collected during loop (cursor is now exhausted, cannot re-iterate)
    working_days = sorted(all_dates)
    absent_dates = []
    for d_str in working_days:
        if d_str not in present_dates:
            dt = datetime.strptime(d_str, '%Y-%m-%d')
            is_sunday = dt.weekday() == 6
            is_holiday = holidays_col.find_one({"date": d_str}) if holidays_col is not None else None
            if not is_sunday and not is_holiday:
                absent_dates.append(d_str)
    
    return jsonify({
        "success": True, "name": name, 
        "total_work": f"{total_sec//3600}h {(total_sec%3600)//60}m",
        "total_work_sec": total_sec,
        "total_expected_work": f"{expected_work_sec//3600}h {(expected_work_sec%3600)//60}m",
        "total_expected_work_sec": expected_work_sec,
        "present_days": len(present_dates),
        "absent_days": len(absent_dates),
        "absent_dates": sorted(absent_dates),
        "overtime_days": overtime_days,
        "early_exit_days": early_exit_days,
        "short_leave_days": short_leave_days,
        "half_day_days": half_day_days,
        "late_arrival_days": late_arrival_days,
        "missing_punch_days": missing_punch_days
    })

@bp.route('/api/recipients', methods=['GET', 'POST', 'DELETE'])
def manage_recipients():
    if request.method == 'GET': return jsonify([r['email'] for r in recipients_col.find()])
    if request.method == 'POST': recipients_col.insert_one({"email": request.json.get('email')}); return jsonify({"success": True})
    if request.method == 'DELETE': recipients_col.delete_one({"email": request.args.get('email')}); return jsonify({"success": True})

@bp.route('/api/holidays', methods=['GET', 'POST', 'DELETE'])
def manage_holidays():
    if request.method == 'GET': return jsonify(list(holidays_col.find({}, {"_id": 0})))
    if request.method == 'POST': holidays_col.update_one({"date": request.json['date']}, {"$set": request.json}, upsert=True); return jsonify({"success": True})
    if request.method == 'DELETE': holidays_col.delete_one({"date": request.args.get('date')}); return jsonify({"success": True})

@bp.route('/api/groups', methods=['GET', 'POST', 'DELETE'])
def manage_groups():
    if request.method == 'GET':
        groups = list(groups_col.find({}, {"_id": 0}))
        if not groups:
            default_g = {"group_name": "Default", "shift_in": "09:00", "lunch_in": "13:00", "lunch_out": "13:45", "shift_out": "18:00", "expected_hours": 8}
            groups_col.insert_one(default_g)
            del default_g["_id"]
            groups.append(default_g)
        return jsonify(groups)
    if request.method == 'POST':
        groups_col.update_one({"group_name": request.json['group_name']}, {"$set": request.json}, upsert=True)
        return jsonify({"success": True})
    if request.method == 'DELETE':
        if request.args.get('group_name') == 'Default': return jsonify({"success": False, "message": "Cannot delete Default"})
        groups_col.delete_one({"group_name": request.args.get('group_name')})
        return jsonify({"success": True})

@bp.route('/api/employees', methods=['GET'])
def get_employees():
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute("SELECT name, registration_date, group_name FROM registered_faces WHERE is_active = 1").fetchall()
    conn.close()
    emps = [{"name": r[0].strip(), "reg_date": r[1], "group_name": r[2] if len(r)>2 else "Default"} for r in rows]
    return jsonify(emps)

@bp.route('/api/update_employee_group', methods=['POST'])
def update_employee_group():
    data = request.json
    name = data.get('name', '').strip()
    group_name = data.get('group_name', 'Default').strip()
    if not name: return jsonify({"success": False, "message": "Name required"})
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.execute("UPDATE registered_faces SET group_name = ? WHERE TRIM(name) = ?", (group_name, name))
        conn.commit()
        conn.close()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)})



# ─────────────────────────────────────────────────────────────────────────────
# BULK RECALCULATION — Fix every historical record in MongoDB
# ─────────────────────────────────────────────────────────────────────────────
_recalc_status = {"running": False, "done": False, "dates": 0, "records": 0, "updated": 0, "error": ""}

def _run_recalculate_all():
    global _recalc_status
    _recalc_status.update({"running": True, "done": False, "dates": 0, "records": 0, "updated": 0, "error": ""})
    try:
        conn = sqlite3.connect(DB_PATH)
        employees = {}
        for r in conn.execute("SELECT name, group_name, registration_date, is_active, leave_date FROM registered_faces"):
            employees[r[0].strip()] = {
                "group_name": r[1] if r[1] else "Default",
                "reg_date":   r[2],
                "is_active":  r[3],
                "leave_date": r[4]
            }
        conn.close()

        all_groups = {g['group_name']: g for g in groups_col.find()}
        today_str = datetime.now().strftime('%Y-%m-%d')

        all_docs = list(attendance_col.find({}, {"_id": 1, "date": 1, "attendance": 1}))
        _recalc_status["dates"] = len(all_docs)

        SKIP_STATUSES = {'Disabled', '-', 'Not Registered', 'Sunday', 'Holiday'}

        for doc in all_docs:
            date_str = doc.get('date')
            if not date_str:
                continue

            raw_att = doc.get('attendance', {})
            if not raw_att:
                continue

            # ── Step 1: Merge duplicates / strip trailing spaces ──────────────
            merged = {}
            for raw_name, record in raw_att.items():
                clean = raw_name.strip()
                if clean not in merged:
                    merged[clean] = record
                else:
                    # Merge history
                    merged[clean]['history'] = sorted(
                        merged[clean].get('history', []) + record.get('history', []),
                        key=lambda x: x['time']
                    )

            # ── Step 2: Recalculate each employee ─────────────────────────────
            updated_att = {}
            doc_changed = (len(merged) != len(raw_att))  # name-cleanup already counts as change

            for name, record in merged.items():
                # Skip special placeholder statuses
                if record.get('status_type') in SKIP_STATUSES:
                    updated_att[name] = record
                    continue

                emp_data = employees.get(name, {})
                emp_group = emp_data.get('group_name', 'Default')

                # Use saved group_rules for historical dates, live rules for today
                saved_rules = record.get('group_rules')
                if date_str < today_str and saved_rules:
                    saved_rules = {k: v for k, v in saved_rules.items() if k != '_id'}
                    group_rules = saved_rules
                else:
                    group_rules = all_groups.get(emp_group) or all_groups.get('Default')
                    if group_rules and '_id' in group_rules:
                        group_rules = {k: v for k, v in group_rules.items() if k != '_id'}

                try:
                    enhanced = get_enhanced_record(name, date_str, record, group_rules=group_rules)
                    _recalc_status["records"] += 1

                    # Detect any change worth writing back
                    if (enhanced.get('total_work') != record.get('total_work') or
                            enhanced.get('status_type') != record.get('status_type') or
                            enhanced.get('shift_total') != record.get('shift_total') or
                            'shift_total' not in record or
                            'time_short' not in record or
                            'total_work_live' not in record):
                        doc_changed = True

                    updated_att[name] = enhanced
                except Exception as ex:
                    print(f">> [RECALC] Error {name} on {date_str}: {ex}")
                    updated_att[name] = record

            if doc_changed:
                attendance_col.update_one(
                    {"_id": doc["_id"]},
                    {"$set": {"attendance": updated_att}}
                )
                _recalc_status["updated"] += 1

    except Exception as e:
        _recalc_status["error"] = str(e)
        print(f">> [RECALC ERROR] {e}")
    finally:
        _recalc_status["running"] = False
        _recalc_status["done"] = True
        print(f">> [RECALC] Done — {_recalc_status['records']} records across "
              f"{_recalc_status['dates']} dates, {_recalc_status['updated']} docs updated.")


@bp.route('/api/recalculate_all', methods=['POST'])
def recalculate_all():
    global _recalc_status
    if _recalc_status["running"]:
        return jsonify({"success": False, "message": "Recalculation already in progress"})
    threading.Thread(target=_run_recalculate_all, daemon=True).start()
    return jsonify({"success": True, "message": "Recalculation started in background"})


@bp.route('/api/recalculate_all/status', methods=['GET'])
def recalculate_status():
    return jsonify(_recalc_status)


@bp.route('/api/upload_auto_report', methods=['POST'])
def upload_auto_report():

    if 'file' not in request.files: return jsonify({"success": False})
    file = request.files['file']
    path = os.path.join(AUTO_REPORT_DIR, file.filename)
    file.save(path)
    return jsonify({"success": True, "path": path})

@bp.route('/api/stop_employee', methods=['POST'])
def stop_employee():
    data = request.json
    name = data.get('name', '').strip()
    leave_date = data.get('leave_date', datetime.now().strftime('%Y-%m-%d'))
    if not name: return jsonify({"success": False, "message": "Name required"})
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.execute("UPDATE registered_faces SET is_active = 0, leave_date = ? WHERE TRIM(name) = ?", (leave_date, name))
        conn.commit()
        conn.close()
        return jsonify({"success": True, "message": f"Employee {name} disabled"})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)})

@bp.route('/api/reactivate_employee', methods=['POST'])
def reactivate_employee():
    data = request.json
    name = data.get('name', '').strip()
    if not name: return jsonify({"success": False, "message": "Name required"})
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.execute("UPDATE registered_faces SET is_active = 1, leave_date = NULL WHERE TRIM(name) = ?", (name,))
        conn.commit()
        conn.close()
        return jsonify({"success": True, "message": f"Employee {name} reactivated"})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)})

@bp.route('/api/login', methods=['POST'])
def api_login():
    data = request.json
    username = data.get('username')
    password = data.get('password')
    
    # Hardcoded credentials for admin and hr
    if username == 'admin' and password == 'admin123':
        return jsonify({"success": True, "user": {"username": "admin", "role": "admin", "name": "System Admin"}})
    elif username == 'hr' and password == 'hr123':
        return jsonify({"success": True, "user": {"username": "hr", "role": "hr", "name": "HR Manager"}})
    
    return jsonify({"success": False, "message": "Invalid username or password"})

@bp.route('/api/send_report_email', methods=['POST'])
def api_send_report_email():
    if 'file' not in request.files:
        return jsonify({"success": False, "message": "No file part"})
    
    file = request.files['file']
    recipients_str = request.form.get('recipients', '')
    recipients = [r.strip() for r in recipients_str.split(',') if r.strip()]
    
    if not recipients:
        return jsonify({"success": False, "message": "No recipients provided"})
    
    temp_path = os.path.join(AUTO_REPORT_DIR, f"temp_{file.filename}")
    file.save(temp_path)
    
    sender, pw = os.getenv("MAIL_USERNAME"), os.getenv("MAIL_PASSWORD")
    success_count = 0
    
    for r in recipients:
        try:
            msg = MIMEMultipart()
            msg['From'] = f"VibeID Reports <{sender}>"
            msg['To'] = r
            msg['Subject'] = f"Manual Attendance Report - {datetime.now().strftime('%Y-%m-%d')}"
            msg.attach(MIMEText("Please find the requested attendance report attached.", 'plain'))
            
            with open(temp_path, 'rb') as f:
                part = MIMEBase('application', 'pdf')
                part.set_payload(f.read())
                encoders.encode_base64(part)
                part.add_header('Content-Disposition', f'attachment; filename="{file.filename}"')
                msg.attach(part)
            
            with smtplib.SMTP(os.getenv("MAIL_SERVER"), int(os.getenv("MAIL_PORT"))) as s:
                s.starttls()
                s.login(sender, pw)
                s.sendmail(sender, r, msg.as_string())
                success_count += 1
        except Exception as e:
            print(f"Error sending email to {r}: {e}")
            
    os.remove(temp_path)
    if success_count > 0:
        return jsonify({"success": True, "message": f"Report sent to {success_count} recipients"})
    return jsonify({"success": False, "message": "Failed to send emails"})

@bp.route('/get_range_reports')
def get_range_reports():
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    if not start_date or not end_date:
        return jsonify({"success": False, "message": "start_date and end_date required"})
        
    try:
        start_dt = datetime.strptime(start_date, '%Y-%m-%d')
        end_dt = datetime.strptime(end_date, '%Y-%m-%d')
        delta = end_dt - start_dt
        all_dates = [(start_dt + timedelta(days=i)).strftime('%Y-%m-%d') for i in range(delta.days + 1)]
        all_dates.sort()
    except Exception as e:
        return jsonify({"success": False, "message": f"Invalid date format: {e}"})
        
    conn = sqlite3.connect(DB_PATH)
    employees = {r[0].strip(): {"reg_date": r[1], "group_name": r[2] if len(r)>2 else "Default", "is_active": r[3], "leave_date": r[4]} for r in conn.execute("SELECT name, registration_date, group_name, is_active, leave_date FROM registered_faces")}
    all_groups = {g['group_name']: g for g in groups_col.find()}
    conn.close()
    names = list(employees.keys())
    
    existing_docs = {d['date']: d for d in attendance_col.find({"date": {"$gte": start_date, "$lte": end_date}})}
    holidays = {h['date']: h for h in holidays_col.find({"date": {"$gte": start_date, "$lte": end_date}})} if holidays_col is not None else {}
    
    records = {}
    for name in names:
        clean_n = name.strip()
        emp_data = employees.get(clean_n, {})
        reg_date = emp_data.get('reg_date')
        emp_group = emp_data.get('group_name', 'Default')
        is_active = emp_data.get('is_active', 1)
        leave_date = emp_data.get('leave_date')
        group_rules = all_groups.get(emp_group) or all_groups.get('Default')
        
        from core.time_utils import to_sec, parse_expected_hours
        expected_sec_per_day = parse_expected_hours(group_rules.get("expected_hours", 8)) * 3600
        
        # If disabled and left before the start of this report range, don't show them at all
        if not is_active and leave_date and leave_date < start_date:
            continue
            
        records[clean_n] = {"name": clean_n, "history": {}, "expected_sec_per_day": expected_sec_per_day, "reg_date": reg_date}
        
        for date_str in all_dates:
            if reg_date and date_str < reg_date:
                records[clean_n]["history"][date_str] = {
                    "status_type": "Not Registered",
                    "IN": "-", "OUT": "-", "LUNCH_IN": "-", "LUNCH_OUT": "-", "total_work": "00:00:00",
                    "time_short": "", "missing_info": ""
                }
                continue

            if not is_active and leave_date and date_str >= leave_date:
                records[clean_n]["history"][date_str] = {
                    "status_type": "Disabled",
                    "IN": "-", "OUT": "-", "LUNCH_IN": "-", "LUNCH_OUT": "-", "total_work": "00:00:00",
                    "time_short": "", "missing_info": ""
                }
                continue
                
            doc = existing_docs.get(date_str)
            att_data = None
            if doc:
                att_data = doc.get("attendance", {}).get(clean_n) or doc.get("attendance", {}).get(clean_n + " ")
                
            today_str = datetime.now().strftime('%Y-%m-%d')
            date_rules = None
            if date_str < today_str and att_data and "group_rules" in att_data:
                date_rules = att_data.get("group_rules")
                if date_rules and "_id" in date_rules:
                    date_rules = {k: v for k, v in date_rules.items() if k != "_id"}
            
            if not date_rules:
                date_rules = group_rules
                
            if att_data:
                enhanced = get_enhanced_record(clean_n, date_str, att_data, group_rules=date_rules)
                status = enhanced.get("status_type", "Absent")
                in_time = enhanced.get("IN", "-")
                out_time = enhanced.get("OUT", "-")
                lunch_in = enhanced.get("LUNCH_IN", "-")
                lunch_out = enhanced.get("LUNCH_OUT", "-")
                total_work = enhanced.get("total_work", "00:00:00")
                time_short = enhanced.get("time_short", "")
                missing_info = enhanced.get("missing_info", "")
            else:
                dt = datetime.strptime(date_str, '%Y-%m-%d')
                is_sunday = dt.weekday() == 6
                is_holiday = holidays.get(date_str)
                
                if is_holiday: status = "Holiday"
                elif is_sunday: status = "Sunday"
                else: status = "Absent"
                
                in_time, out_time, lunch_in, lunch_out, total_work = "-", "-", "-", "-", "00:00:00"
                time_short, missing_info = "", ""
                
            records[clean_n]["history"][date_str] = {
                "status_type": status,
                "IN": in_time,
                "OUT": out_time,
                "LUNCH_IN": lunch_in,
                "LUNCH_OUT": lunch_out,
                "total_work": total_work,
                "time_short": time_short,
                "missing_info": missing_info
            }
            
    return jsonify({"success": True, "dates": all_dates, "records": records})
