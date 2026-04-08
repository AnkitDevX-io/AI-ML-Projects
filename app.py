# app.py - AI Surveillance Dashboard with Cloudinary Support
from flask import (
    Flask, render_template, send_from_directory,
    redirect, url_for, request, session, flash, jsonify
)
import os
import subprocess
import pathlib
from datetime import datetime
from werkzeug.utils import secure_filename

import database
import config

# Import Cloudinary if enabled
if config.USE_CLOUDINARY:
    import cloud_upload

# -------------------- APP CONFIG --------------------
app = Flask(__name__, template_folder='templates', static_folder='static')
app.secret_key = os.environ.get("APP_SECRET_KEY", "supersecretkey")  # change for production

# Admin credentials
ADMIN_USERNAME = getattr(config, "ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = getattr(config, "ADMIN_PASSWORD", "1234")

# Upload folders
UPLOAD_FOLDER = "uploads"
ALLOWED_EXTENSIONS = {'.mp4', '.avi', '.mov', '.mkv'}

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(os.path.join(app.static_folder, 'videos'), exist_ok=True)

# Ensure DB exists
database.create_table()

# -------------------- HELPERS --------------------
def allowed_file(filename: str) -> bool:
    return '.' in filename and os.path.splitext(filename.lower())[1] in ALLOWED_EXTENSIONS

def require_login() -> bool:
    return 'logged_in' in session

def datetime_now_slug() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")

def format_event_data(event_row):
    """
    Format event row from database into a dict with proper field names.
    Handles both old schema (4 fields) and new schema (7 fields).
    """
    if len(event_row) >= 7:
        # New schema: id, timestamp, event_type, file_path, cloud_url, camera_id, upload_status
        return {
            'id': event_row[0],
            'timestamp': event_row[1],
            'event_type': event_row[2],
            'file_path': event_row[3],
            'cloud_url': event_row[4] if len(event_row) > 4 else None,
            'camera_id': event_row[5] if len(event_row) > 5 else None,
            'upload_status': event_row[6] if len(event_row) > 6 else 'unknown',
            'has_cloud': event_row[4] is not None if len(event_row) > 4 else False,
            'has_local': os.path.exists(event_row[3]) if event_row[3] else False
        }
    else:
        # Old schema: id, timestamp, event_type, file_path
        return {
            'id': event_row[0],
            'timestamp': event_row[1],
            'event_type': event_row[2],
            'file_path': event_row[3],
            'cloud_url': None,
            'camera_id': None,
            'upload_status': 'local_only',
            'has_cloud': False,
            'has_local': os.path.exists(event_row[3]) if event_row[3] else False
        }

# -------------------- ROUTES --------------------
@app.route('/')
def home():
    if not require_login():
        return redirect(url_for('login'))
    
    events_raw = database.fetch_all_events()
    events = [format_event_data(e) for e in events_raw]
    
    # Get statistics
    stats = database.get_database_stats()
    
    return render_template('dashboard.html', 
                         events=events, 
                         stats=stats,
                         cloudinary_enabled=config.USE_CLOUDINARY)

# ---------- LOGIN ----------
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        uname = request.form.get('username', '')
        pwd = request.form.get('password', '')
        if uname == ADMIN_USERNAME and pwd == ADMIN_PASSWORD:
            session['logged_in'] = True
            flash("Login successful!", "success")
            return redirect(url_for('home'))
        flash("Invalid credentials!", "danger")
        return redirect(url_for('login'))
    return render_template('login.html')

# ---------- LOGOUT ----------
@app.route('/logout')
def logout():
    session.pop('logged_in', None)
    flash("Logged out.", "info")
    return redirect(url_for('login'))

# ---------- SERVE FILES ----------
@app.route('/videos/<path:filename>')
def serve_video(filename):
    """Serve generated surveillance clips and snapshots from static/videos/"""
    return send_from_directory(os.path.join(app.static_folder, 'videos'), filename)

@app.route('/uploads/<path:filename>')
def serve_upload(filename):
    """Serve original uploaded videos (for reference if needed)."""
    return send_from_directory(UPLOAD_FOLDER, filename)

# ---------- VIEW EVENT ----------
@app.route('/event/<int:event_id>')
def view_event(event_id):
    if not require_login():
        return redirect(url_for('login'))
    
    events_raw = database.fetch_all_events()
    evt = None
    for e in events_raw:
        if e[0] == event_id:
            evt = format_event_data(e)
            break
    
    if not evt:
        flash("Event not found.", "warning")
        return redirect(url_for('home'))
    
    return render_template('view_event.html', event=evt)

# ---------- DELETE EVENT + VIDEO ----------
@app.route('/event/<int:event_id>/delete', methods=['POST'])
def delete_event(event_id):
    """Delete an event record, its local file, and optionally its cloud file."""
    if not require_login():
        return redirect(url_for('login'))

    # Find event in DB
    events_raw = database.fetch_all_events()
    evt = None
    for e in events_raw:
        if e[0] == event_id:
            evt = format_event_data(e)
            break

    if not evt:
        flash("Event not found.", "warning")
        return redirect(url_for('home'))

    # Delete from Cloudinary if exists
    if config.USE_CLOUDINARY and evt['cloud_url']:
        try:
            # Extract public_id from cloud_url
            # URL format: https://res.cloudinary.com/.../upload/v123456/folder/public_id.mp4
            parts = evt['cloud_url'].split('/')
            # Find the upload index
            if 'upload' in parts:
                upload_idx = parts.index('upload')
                # Everything after /upload/vXXXXXX/ is the public_id (without extension)
                public_id_parts = parts[upload_idx + 2:]  # Skip 'upload' and 'vXXXXXX'
                public_id = '/'.join(public_id_parts).rsplit('.', 1)[0]  # Remove extension
                
                success = cloud_upload.delete_from_cloudinary(public_id, resource_type="video")
                if success:
                    print(f"☁️ Deleted from Cloudinary: {public_id}")
                else:
                    print(f"⚠️ Could not delete from Cloudinary: {public_id}")
        except Exception as e:
            print(f"❌ Error deleting from Cloudinary: {e}")

    # Delete local file
    file_path = evt['file_path']
    try:
        if file_path:
            base_dir = os.path.dirname(os.path.abspath(__file__))

            # If path is relative like 'static/videos/xyz.mp4'
            if not os.path.isabs(file_path):
                abs_path = os.path.join(base_dir, file_path)
            else:
                abs_path = file_path

            if os.path.exists(abs_path):
                os.remove(abs_path)
                print(f"🗑 Deleted local file: {abs_path}")
            else:
                print(f"⚠️ Local file not found: {abs_path}")
    except Exception as e:
        print(f"❌ Error deleting local file: {e}")

    # Delete from database
    database.delete_event(event_id)
    flash("Event deleted successfully (cloud and local).", "success")
    return redirect(url_for('home'))

# ---------- RETRY FAILED UPLOAD ----------
@app.route('/event/<int:event_id>/retry_upload', methods=['POST'])
def retry_upload(event_id):
    """Retry uploading a failed event to Cloudinary."""
    if not require_login():
        return redirect(url_for('login'))
    
    if not config.USE_CLOUDINARY:
        flash("Cloudinary is disabled.", "warning")
        return redirect(url_for('home'))
    
    # Find event
    events_raw = database.fetch_all_events()
    evt = None
    for e in events_raw:
        if e[0] == event_id:
            evt = format_event_data(e)
            break
    
    if not evt:
        flash("Event not found.", "warning")
        return redirect(url_for('home'))
    
    if not evt['has_local']:
        flash("Local file not found. Cannot retry upload.", "danger")
        return redirect(url_for('home'))
    
    # Retry upload
    try:
        result = cloud_upload.upload_video(
            path=evt['file_path'],
            camera_id=evt['camera_id'],
            event_type=evt['event_type'].split('(')[0].strip(),
            delete_local=False  # Don't delete on retry
        )
        
        if result['success']:
            database.update_cloud_url(event_id, result['url'], 'uploaded')
            flash("Upload successful!", "success")
        else:
            flash("Upload failed. Check logs.", "danger")
    except Exception as e:
        flash(f"Upload error: {e}", "danger")
    
    return redirect(url_for('view_event', event_id=event_id))

# ---------- UPLOAD & ANALYZE ----------
@app.route('/upload', methods=['GET', 'POST'])
def upload_video():
    if not require_login():
        return redirect(url_for('login'))

    if request.method == 'POST':
        file = request.files.get('file')
        if not file or file.filename.strip() == '':
            flash("No file selected.", "warning")
            return redirect(url_for('upload_video'))

        if not allowed_file(file.filename):
            flash("Invalid file type. Allowed: .mp4 .avi .mov .mkv", "danger")
            return redirect(url_for('upload_video'))

        safe_name = secure_filename(file.filename)
        final_name = f"{datetime_now_slug()}_{safe_name}"
        filepath = os.path.join(UPLOAD_FOLDER, final_name)
        file.save(filepath)
        flash(f"Uploaded: {final_name}", "info")

        # Run analysis safely (absolute path)
        abs_path = str(pathlib.Path(filepath).resolve())
        try:
            flash("Analyzing video… please wait.", "info")
            completed = subprocess.run(
                ['python', 'main.py', abs_path],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                timeout=300  # 5 minute timeout
            )
            print("=== main.py output ===")
            print(completed.stdout)
            print("======================")

            if completed.returncode == 0:
                flash("Analysis complete. Results added to dashboard.", "success")
            else:
                flash("Analysis finished with warnings. Check logs.", "warning")
        except subprocess.TimeoutExpired:
            flash("Analysis timed out (5 min limit).", "danger")
        except Exception as e:
            flash(f"Error running analysis: {e}", "danger")

        return redirect(url_for('home'))

    return render_template('upload.html')

# ---------- API: Get Event Status ----------
@app.route('/api/event/<int:event_id>/status')
def api_event_status(event_id):
    """API endpoint to check upload status of an event."""
    if not require_login():
        return jsonify({'error': 'Unauthorized'}), 401
    
    events_raw = database.fetch_all_events()
    for e in events_raw:
        if e[0] == event_id:
            evt = format_event_data(e)
            return jsonify({
                'id': evt['id'],
                'upload_status': evt['upload_status'],
                'has_cloud': evt['has_cloud'],
                'cloud_url': evt['cloud_url']
            })
    
    return jsonify({'error': 'Event not found'}), 404

# ---------- API: Database Stats ----------
@app.route('/api/stats')
def api_stats():
    """API endpoint for dashboard statistics."""
    if not require_login():
        return jsonify({'error': 'Unauthorized'}), 401
    
    stats = database.get_database_stats()
    
    # Add Cloudinary stats if enabled
    if config.USE_CLOUDINARY:
        try:
            cloud_stats = cloud_upload.get_cloudinary_stats()
            if cloud_stats:
                stats['cloudinary'] = cloud_stats
        except:
            pass
    
    return jsonify(stats)

# ---------- SETTINGS PAGE ----------
@app.route('/settings')
def settings():
    if not require_login():
        return redirect(url_for('login'))
    
    settings_data = {
        'cloudinary_enabled': config.USE_CLOUDINARY,
        'delete_local_after_upload': getattr(config, 'DELETE_LOCAL_AFTER_UPLOAD', False),
        'email_alerts': getattr(config, 'SEND_EMAIL', False),
        'cameras': config.CAMERAS if hasattr(config, 'CAMERAS') else [],
        'event_folder': config.EVENT_FOLDER
    }
    
    return render_template('settings.html', settings=settings_data)

# -------------------- MAIN --------------------
if __name__ == '__main__':
    print("=" * 60)
    print("🌐 AI Surveillance Dashboard")
    print("=" * 60)
    print(f"📍 URL: http://127.0.0.1:5000")
    print(f"👤 Login: {ADMIN_USERNAME} / {ADMIN_PASSWORD}")
    print(f"☁️  Cloudinary: {'ENABLED' if config.USE_CLOUDINARY else 'DISABLED'}")
    print("=" * 60)
    app.run(host='0.0.0.0', port=5000, debug=True)