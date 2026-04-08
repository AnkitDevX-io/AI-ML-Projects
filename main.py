# =================== AI SURVEILLANCE SYSTEM - WITH CLOUDINARY =================== #
# ✔ Multi-camera grid display (side-by-side / 2x2 grid)
# ✔ FIXED fight detection (no more false positives)
# ✔ Better event classification logic
# ✔ Thread-safe OpenCV with combined view
# ✔ ☁️ Cloudinary cloud storage integration
# ✔ Production-ready for final year project
# ================================================================================ #

import os, cv2, time, threading, warnings, subprocess
from datetime import datetime
from collections import deque
import numpy as np

import database, config
import email_alert
# # Import Telegram alerts
# if getattr(config, "SEND_TELEGRAM", False):
#     import telegram_alert
from models.load_model import load_yolo_model

# Import cloud upload if enabled
if config.USE_CLOUDINARY:
    import cloud_upload
    
# Import video converter
try:
    import video_converter
    HAS_CONVERTER = True
except ImportError:
    HAS_CONVERTER = False

# ---------------- SETTINGS (Improved Thresholds) ----------------
PRE_EVENT_SECONDS  = 5
POST_EVENT_SECONDS = 5

YOLO_CONF          = getattr(config, "YOLO_CONF", 0.25)
MIN_MOTION_AREA    = getattr(config, "MIN_MOTION_AREA", 4000)

# Fight detection tuning (FIXED VALUES)
FIGHT_IOU_THRESHOLD = 0.20     # Increased overlap requirement (was 0.15)
FIGHT_MIN_FRAMES    = 12       # Longer persistence needed (was 8)

CROWD_THRESHOLD    = 6
TRAFFIC_VEHICLES   = 3
ACCIDENT_IOU_MIN   = 0.02

warnings.filterwarnings("ignore")
os.makedirs(config.EVENT_FOLDER, exist_ok=True)
database.create_table()

# ---------------- LOAD MODEL ONCE ----------------
print("\n🧠 Loading YOLOv8 model (shared across cameras)...")
model, labels = load_yolo_model(conf=YOLO_CONF)
print("✅ YOLO model loaded!\n")

# ---------------- OPENCV THREAD LOCK ----------------
opencv_lock = threading.Lock()

# ---------------- SHARED FRAME STORAGE ----------------
shared_frames = {}
frame_locks = {}

# ---------------- UPLOAD QUEUE (for background uploads) ----------------
upload_queue = []
upload_queue_lock = threading.Lock()

# ---------------- HELPERS ----------------
def iou_xyxy(a, b):
    """Calculate IoU between two bounding boxes"""
    xA = max(a[0], b[0]); yA = max(a[1], b[1])
    xB = min(a[2], b[2]); yB = min(a[3], b[3])
    inter = max(0, xB-xA) * max(0, yB-yA)
    areaA = max(1,(a[2]-a[0])*(a[3]-a[1]))
    areaB = max(1,(b[2]-b[0])*(b[3]-b[1]))
    return inter / (areaA + areaB - inter + 1e-5)

def save_clip(frames, fps, w, h, event_type, cam_id):
    """
    Save event clip, upload to Cloudinary, and send email with cloud link
    """
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    timestamp_db = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    safe_type = event_type.replace(" ", "_")
    filename = f"{config.EVENT_FOLDER}/{safe_type}_{cam_id}_{ts}.mp4"

    # --- Save video locally with H.264 codec (web-compatible) ---
    # Try H.264 codec first (best for web), fallback to mp4v
    fourcc_options = [
        cv2.VideoWriter_fourcc(*"avc1"),  # H.264 (best)
        cv2.VideoWriter_fourcc(*"H264"),  # Alternative H.264
        cv2.VideoWriter_fourcc(*"X264"),  # x264 codec
        cv2.VideoWriter_fourcc(*"mp4v")   # Fallback
    ]
    
    out = None
    for fourcc in fourcc_options:
        out = cv2.VideoWriter(filename, fourcc, fps, (w, h))
        if out.isOpened():
            break
    
    if not out or not out.isOpened():
        print(f"❌ Failed to create video writer for {filename}")
        return
    
    for f in frames:
        out.write(f)
    out.release()

    print(f"💾 Saved → {filename}")
    
    # --- Convert to web-compatible format if needed ---
    if HAS_CONVERTER and config.USE_CLOUDINARY:
        filename = video_converter.convert_to_web_format(filename)

    # --- Insert initial DB record (with pending status) ---
    event_id = database.insert_event(
        timestamp=timestamp_db,
        event_type=f"{event_type} ({cam_id})",
        file_path=filename,
        cloud_url=None,
        camera_id=cam_id,
        upload_status='pending'
    )

    if not event_id:
        print(f"❌ Failed to save event to database")
        return

    # --- Cloudinary Upload + Email (Background Thread) ---
    if config.USE_CLOUDINARY:
        def process_cloud_upload():
            try:
                print(f"☁️ Uploading {filename} to Cloudinary...")
                
                # Upload to cloud
                upload_result = cloud_upload.upload_video(
                    path=filename,
                    camera_id=cam_id,
                    event_type=safe_type,
                    delete_local=config.DELETE_LOCAL_AFTER_UPLOAD
                )

                if upload_result['success']:
                    cloud_url = upload_result['url']
                    
                    # Update database with cloud URL
                    database.update_cloud_url(
                        event_id=event_id,
                        cloud_url=cloud_url,
                        upload_status='uploaded'
                    )
                    
                    print(f"✅ Cloud upload complete! URL: {cloud_url}")

                    # Send email with Cloudinary link
                    if config.SEND_EMAIL:
                        email_alert.send_email_alert(
                            cam_id=cam_id,
                            event_label=event_type,
                            video_url=cloud_url
                        )
                        print("📧 Email alert with Cloudinary link sent!")
                    # # Send Telegram alert if enabled
                    # if config.SEND_TELEGRAM:
                    #     telegram_alert.send_telegram_alert(
                    #         cam_id=cam_id,
                    #         event_type=event_type,
                    #         video_url=cloud_url
                    #     )
                    #     print("📲 Telegram alert sent!")
                else:
                    # Upload failed - update status
                    database.update_cloud_url(event_id, None, 'failed')
                    print(f"❌ Cloud upload failed for {filename}")
                    
                    # Send email with local file if configured
                    if config.SEND_EMAIL:
                        email_alert.send_email_alert(
                            cam_id=cam_id,
                            event_label=event_type,
                            video_url=None
                        )

            except Exception as e:
                print(f"❌ Error in cloud upload process: {e}")
                database.update_cloud_url(event_id, None, 'error')

        # Run upload in background thread
        threading.Thread(target=process_cloud_upload, daemon=True).start()

    # --- Fallback: Email with local attachment (if Cloudinary is OFF) ---
    elif config.SEND_EMAIL:
        try:
            threading.Thread(
                target=email_alert.send_email_alert,
                args=(cam_id, event_type, None),
                daemon=True
            ).start()
            print("📧 Email alert triggered (Cloudinary disabled)")
        except Exception as e:
            print(f"❌ Failed to send email: {e}")


# ---------------- IP CAMERA (FFMPEG PIPE) ----------------
def open_ip_camera(url, width, height, fps):
    """Open IP camera stream using ffmpeg"""
    cmd = [
        "ffmpeg", "-loglevel", "quiet",
        "-i", url,
        "-f", "rawvideo",
        "-pix_fmt", "bgr24",
        "-s", f"{width}x{height}",
        "-r", str(fps),
        "-"
    ]
    return subprocess.Popen(cmd, stdout=subprocess.PIPE, bufsize=10**8)

# ---------------- EVENT CLASSIFICATION ----------------
def classify_event(frame, results):
    """
    Classify detected objects into events
    Returns: (event_detected, event_label, persons, vehicles)
    """
    persons, vehicles = [], []

    for r in results:
        for b in r.boxes:
            x1, y1, x2, y2 = map(int, b.xyxy[0])
            cls = int(b.cls[0])
            conf = float(b.conf[0])
            
            if conf < YOLO_CONF:
                continue
                
            label = labels[cls] if cls < len(labels) else str(cls)

            if label == "person":
                persons.append((x1, y1, x2, y2))
            elif label in ("car", "truck", "bus", "motorbike", "bicycle"):
                vehicles.append((x1, y1, x2, y2))

            # Draw bounding box
            cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 0, 0), 2)
            cv2.putText(frame, f"{label} {conf:.2f}", (x1, y1-6),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 1)

    # Event detection logic
    if len(persons) >= CROWD_THRESHOLD:
        return True, "Crowd Gathering", persons, vehicles

    if len(vehicles) >= TRAFFIC_VEHICLES:
        return True, "Traffic Activity", persons, vehicles

    # Check for accidents (person-vehicle overlap)
    for v in vehicles:
        for p in persons:
            if iou_xyxy(v, p) > ACCIDENT_IOU_MIN:
                return True, "Possible Accident", persons, vehicles

    # Return detected objects even if no event
    if persons or vehicles:
        return False, "Detected Objects", persons, vehicles
    
    return False, "No Objects", persons, vehicles

# ---------------- CAMERA THREAD ----------------
def run_camera(cam_id, source, cam_config=None):
    """Main camera processing loop"""
    print(f"\n🎥 Starting {cam_id} → {source}")

    # Get camera-specific config
    if cam_config is None:
        cam_config = {}
    
    width = cam_config.get("width", 640)
    height = cam_config.get("height", 480)
    fps = cam_config.get("fps", config.DEFAULT_CAMERA_FPS)
    use_ffmpeg = cam_config.get("use_ffmpeg", False)

    is_ip = isinstance(source, str) and (source.startswith("http") or source.startswith("rtsp"))

    # Force OpenCV for IP cameras if use_ffmpeg is False
    if is_ip and not use_ffmpeg:
        is_ip = False
        print(f"📹 {cam_id} using OpenCV instead of ffmpeg")

    if is_ip:
        # IP Camera using ffmpeg
        try:
            pipe = open_ip_camera(source, width, height, fps)
            print(f"✅ {cam_id} opened via ffmpeg ({width}x{height} @ {fps}fps)")
        except Exception as e:
            print(f"❌ {cam_id} failed to open: {e}")
            return
    else:
        # USB/Laptop Camera OR IP Camera via OpenCV
        cap = cv2.VideoCapture(source)
        if not cap.isOpened():
            print(f"❌ {cam_id} cannot open source")
            return
        
        # For IP cameras, reduce buffer to get latest frames
        if isinstance(source, str) and source.startswith("http"):
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        cap.set(cv2.CAP_PROP_FPS, fps)
        
        # Get actual values
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = int(cap.get(cv2.CAP_PROP_FPS)) or fps
        
        print(f"✅ {cam_id} opened ({width}x{height} @ {fps}fps)")

    # Initialize tracking variables
    pre_buffer = deque(maxlen=fps * PRE_EVENT_SECONDS)
    bg = None
    event_active = False
    event_frames = []
    post_deadline = None
    fight_streak = 0  # Fight persistence counter
    event_label = None

    frame_count = 0
    start_time = time.time()

    while True:
        try:
            # Read frame
            if is_ip:
                raw = pipe.stdout.read(width * height * 3)
                if not raw or len(raw) != width * height * 3:
                    print(f"⚠️ {cam_id} stream interrupted")
                    break
                temp_frame = np.frombuffer(raw, np.uint8).reshape((height, width, 3))
                frame = temp_frame.copy()
            else:
                ret, frame = cap.read()
                if not ret:
                    print(f"⚠️ {cam_id} cannot read frame")
                    break

            frame_count += 1
            
            # Ensure writable
            if not frame.flags.writeable:
                frame = np.array(frame, copy=True)
            
            # Resize if needed
            if frame.shape[1] != width or frame.shape[0] != height:
                frame = cv2.resize(frame, (width, height))
            
            pre_buffer.append(frame.copy())

            # Motion detection
            gray = cv2.GaussianBlur(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (21, 21), 0)
            if bg is None:
                bg = gray
                continue

            delta = cv2.absdiff(bg, gray)
            thr = cv2.threshold(delta, 30, 255, cv2.THRESH_BINARY)[1]
            thr = cv2.dilate(thr, None, 2)
            cnt, _ = cv2.findContours(thr, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            motion = any(cv2.contourArea(c) > MIN_MOTION_AREA for c in cnt)

            event_detected = False
            label = "Motion Detected"
            persons = []
            vehicles = []

            if motion:
                # Run YOLO detection
                results = model(frame, conf=YOLO_CONF, verbose=False)
                detected, label, persons, vehicles = classify_event(frame, results)

                # ---------- FIXED FIGHT DETECTION ----------
                fight_now = False
                if len(persons) >= 2:
                    overlaps = 0
                    for i in range(len(persons)):
                        for j in range(i+1, len(persons)):
                            if iou_xyxy(persons[i], persons[j]) > FIGHT_IOU_THRESHOLD:
                                overlaps += 1

                    if overlaps > 0:
                        fight_streak += 1
                    else:
                        fight_streak = 0  # ✅ COMPLETE RESET when no overlaps

                    # Only trigger fight if persistent
                    if fight_streak >= FIGHT_MIN_FRAMES:
                        fight_now = True
                else:
                    fight_streak = 0  # ✅ RESET when less than 2 people
                # ---------- END FIGHT DETECTION ----------

                if fight_now:
                    event_detected = True
                    label = "Possible Fight"
                elif detected:
                    event_detected = True

            now = time.time()

            # Event state machine
            if event_detected and not event_active:
                # Start new event
                event_active = True
                event_label = label
                event_frames = list(pre_buffer)
                post_deadline = now + POST_EVENT_SECONDS
                print(f"🚨 {cam_id} EVENT START → {event_label}")

            elif event_detected and event_active:
                # Continue event
                event_frames.append(frame)
                post_deadline = now + POST_EVENT_SECONDS
                
                # Upgrade event if fight detected during other event
                if event_label != "Possible Fight" and label == "Possible Fight":
                    event_label = "Possible Fight"

            elif event_active and now <= post_deadline:
                # Post-event recording
                event_frames.append(frame)

            elif event_active and now > post_deadline:
                # Save event (with cloud upload)
                if len(event_frames) > fps:
                    threading.Thread(
                        target=save_clip,
                        args=(event_frames, fps, width, height, event_label, cam_id),
                        daemon=True
                    ).start()
                event_active = False
                event_frames = []
                fight_streak = 0  # Reset fight counter after event

            # Display info
            elapsed = time.time() - start_time
            current_fps = frame_count / elapsed if elapsed > 0 else 0
            
            # Add cloud status indicator
            cloud_status = "☁️ Cloud: ON" if config.USE_CLOUDINARY else "💾 Local Only"
            status_text = f"{cam_id} | {event_label if event_active else 'Idle'} | FPS: {current_fps:.1f} | {cloud_status}"
            
            cv2.putText(frame, status_text, (10, 30), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
            
            # Add person count and fight streak (for debugging)
            if persons:
                cv2.putText(frame, f"Persons: {len(persons)} | Streak: {fight_streak}", (10, 60),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
            
            # Store frame for combined view
            with frame_locks.get(cam_id, threading.Lock()):
                shared_frames[cam_id] = frame.copy()

        except Exception as e:
            print(f"❌ {cam_id} error: {e}")
            break

    # Cleanup
    if is_ip:
        pipe.terminate()
        pipe.wait()
    else:
        cap.release()

    # Remove from shared frames
    if cam_id in shared_frames:
        del shared_frames[cam_id]
    
    print(f"🛑 {cam_id} stopped")

# ---------------- COMBINED DISPLAY FUNCTION ----------------
def display_combined_view():
    """Display all cameras in a single grid window"""
    print("🖥️  Starting combined surveillance view...")
    
    window_name = "AI Surveillance - Multi-Camera View"
    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
    
    while True:
        try:
            available_frames = list(shared_frames.items())
            
            if not available_frames:
                # Show waiting screen
                waiting_frame = np.zeros((480, 640, 3), dtype=np.uint8)
                cv2.putText(waiting_frame, "Waiting for cameras...", (150, 240),
                           cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
                cv2.imshow(window_name, waiting_frame)
            else:
                # Calculate grid layout
                num_cams = len(available_frames)
                
                if num_cams == 1:
                    # Single camera - full screen
                    combined = available_frames[0][1].copy()
                    
                elif num_cams == 2:
                    # Two cameras - side by side
                    frames_list = [frame.copy() for _, frame in available_frames]
                    
                    # Ensure same height
                    max_height = max(f.shape[0] for f in frames_list)
                    resized = []
                    for f in frames_list:
                        if f.shape[0] != max_height:
                            aspect = f.shape[1] / f.shape[0]
                            new_width = int(max_height * aspect)
                            f = cv2.resize(f, (new_width, max_height))
                        resized.append(f)
                    
                    combined = np.hstack(resized)
                    
                elif num_cams <= 4:
                    # 2x2 grid for 3-4 cameras
                    frames_list = [frame.copy() for _, frame in available_frames]
                    
                    # Pad to 4 if needed
                    while len(frames_list) < 4:
                        blank = np.zeros_like(frames_list[0])
                        cv2.putText(blank, "No Camera", (50, 240),
                                   cv2.FONT_HERSHEY_SIMPLEX, 1, (100, 100, 100), 2)
                        frames_list.append(blank)
                    
                    # Resize all to same size
                    target_size = (640, 480)
                    resized = [cv2.resize(f, target_size) for f in frames_list]
                    
                    # Create 2x2 grid
                    row1 = np.hstack([resized[0], resized[1]])
                    row2 = np.hstack([resized[2], resized[3]])
                    combined = np.vstack([row1, row2])
                    
                else:
                    # For more cameras, create dynamic grid
                    cols = 3
                    rows = (num_cams + cols - 1) // cols
                    target_size = (640, 480)
                    
                    frames_list = [cv2.resize(frame.copy(), target_size) 
                                  for _, frame in available_frames]
                    
                    # Pad to fill grid
                    while len(frames_list) < rows * cols:
                        blank = np.zeros((target_size[1], target_size[0], 3), dtype=np.uint8)
                        frames_list.append(blank)
                    
                    # Create grid
                    grid_rows = []
                    for r in range(rows):
                        row_frames = frames_list[r*cols:(r+1)*cols]
                        grid_rows.append(np.hstack(row_frames))
                    combined = np.vstack(grid_rows)
                
                cv2.imshow(window_name, combined)
            
            key = cv2.waitKey(30) & 0xFF
            if key == ord('q'):
                print("🛑 Combined view stopped by user")
                break
                
        except Exception as e:
            print(f"⚠️ Display error: {e}")
            time.sleep(0.1)
    
    cv2.destroyWindow(window_name)

# ---------------- BACKGROUND UPLOAD RETRY THREAD ----------------
def retry_failed_uploads_loop():
    """
    Background thread that periodically retries failed uploads
    """
    if not config.USE_CLOUDINARY:
        return
    
    retry_interval = getattr(config, 'CLOUDINARY_UPLOAD_SETTINGS', {}).get('retry_interval', 300)  # 5 min default
    
    print(f"🔄 Started upload retry service (checking every {retry_interval}s)")
    
    while True:
        time.sleep(retry_interval)
        
        try:
            pending = database.get_pending_uploads()
            
            if pending:
                print(f"🔄 Retrying {len(pending)} pending uploads...")
                
                for event in pending:
                    event_id = event[0]
                    file_path = event[3]
                    camera_id = event[5]
                    
                    if not os.path.exists(file_path):
                        database.update_cloud_url(event_id, None, 'file_missing')
                        continue
                    
                    # Extract event type from file path
                    event_type = os.path.basename(file_path).split('_')[0]
                    
                    result = cloud_upload.upload_video(
                        path=file_path,
                        camera_id=camera_id,
                        event_type=event_type,
                        delete_local=config.DELETE_LOCAL_AFTER_UPLOAD
                    )
                    
                    if result['success']:
                        database.update_cloud_url(event_id, result['url'], 'uploaded')
                        print(f"✅ Retry successful for event {event_id}")
                    
                    time.sleep(2)  # Don't overwhelm Cloudinary
                    
        except Exception as e:
            print(f"⚠️ Error in retry service: {e}")

# ---------------- MAIN ----------------
if __name__ == "__main__":
    print("=" * 70)
    print("🚀 AI SURVEILLANCE SYSTEM - MULTI-CAMERA (WITH CLOUDINARY)")
    print("=" * 70)
    print(f"📹 Total Cameras: {len(config.CAMERAS)}")
    print(f"⚙️  Fight Detection: IOU={FIGHT_IOU_THRESHOLD}, MinFrames={FIGHT_MIN_FRAMES}")
    
    if config.USE_CLOUDINARY:
        print(f"☁️  Cloud Storage: ENABLED (Cloudinary)")
        print(f"   └─ Auto-delete local: {config.DELETE_LOCAL_AFTER_UPLOAD}")
    else:
        print(f"💾 Cloud Storage: DISABLED (Local only)")
    
    print("Press 'Q' in the window to stop all cameras")
    print("=" * 70)

    # Initialize frame locks for each camera
    for cam in config.CAMERAS:
        frame_locks[cam["id"]] = threading.Lock()

    # Start upload retry service (if Cloudinary enabled)
    if config.USE_CLOUDINARY and config.CLOUDINARY_UPLOAD_SETTINGS.get('retry_failed_uploads', True):
        retry_thread = threading.Thread(target=retry_failed_uploads_loop, daemon=True)
        retry_thread.start()

    # Start camera threads
    threads = []
    for cam in config.CAMERAS:
        t = threading.Thread(
            target=run_camera,
            args=(cam["id"], cam["source"], cam),
            daemon=True
        )
        t.start()
        threads.append(t)
        time.sleep(0.8)

    # Start combined display in main thread
    try:
        display_combined_view()
    except KeyboardInterrupt:
        print("\n⚠️ Keyboard interrupt - shutting down...")
    finally:
        cv2.destroyAllWindows()
        time.sleep(0.5)
        print("\n✅ All cameras stopped. System shutdown complete.")
        
        # Show final statistics
        if config.USE_CLOUDINARY:
            stats = cloud_upload.get_cloudinary_stats()
            if stats:
                print("\n📊 Cloudinary Usage Stats:")
                print(f"   Resources: {stats.get('resources', 'N/A')}")
                print(f"   Storage: {stats.get('storage', 0) / (1024**2):.2f} MB")