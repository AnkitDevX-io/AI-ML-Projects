# ===================== config.py =====================
# AI Surveillance System – Multi-Camera Configuration
# With Cloudinary Cloud Storage Integration
# ====================================================

# ===================== PATH SETTINGS =====================
EVENT_FOLDER = "static/videos"
DB_PATH = "database.db"

# ===================== MOTION DETECTION =====================
# Increase if you see too many false triggers
MIN_MOTION_AREA = 4000

# ===================== YOLO SETTINGS =====================
# YOLOv8 model path
YOLO_MODEL_PATH = "models/yolov8m.pt"

# Confidence threshold
# 0.25–0.35 is best for fight detection
YOLO_CONF = 0.25

# ===================== CAMERA SETTINGS =====================
# Default FPS fallback (used when IP camera returns FPS=0)
DEFAULT_CAMERA_FPS = 20

# ===================== MULTI-CAMERA CONFIG =====================
# Add unlimited cameras here

CAMERAS = [
    {
        "id": "CAM_1",
        "source": 0,                  # Built-in laptop camera
        "width": 640,
        "height": 480,
        "fps": 15,
        "use_ffmpeg": False
    },
    {
        "id": "CAM_2",
        "source": "http://10.12.253.124:8080/video",
        "width": 640,
        "height": 480,
        "fps": 15,
        "use_ffmpeg": False
    }
]

# ===================== CLOUDINARY SETTINGS =====================
# Cloud storage for event videos
USE_CLOUDINARY = True   # Enable/disable cloud upload
DELETE_LOCAL_AFTER_UPLOAD = True  # Delete local videos after successful cloud upload

CLOUDINARY = {
    "cloud_name": "clodinary cloud name paste here",
    "api_key": "api key here",
    "api_secret": "api secrete key here"
}

# Upload settings
CLOUDINARY_UPLOAD_SETTINGS = {
    "organize_by_camera": True,     # Create separate folders per camera
    "organize_by_event": True,      # Create subfolders by event type
    "max_video_size_mb": 100,       # Skip videos larger than this
    "retry_failed_uploads": True,   # Retry uploads that fail
    "max_retries": 3
}


# # ===================== TELEGRAM ALERTS =====================
# SEND_TELEGRAM = True  # Enable/disable Telegram notifications

# TELEGRAM = {
#     "bot_token": "8196383685:AAETMLQdwZH7bknDuPuXBihcPM57HR0gF4o",
#     "chat_id": 2027116609
# }


# # Telegram alert settings
# TELEGRAM_SETTINGS = {
#     "send_video": True,          # Send video file if no cloud URL
#     "send_snapshot": True,       # Send snapshot image
#     "max_video_size_mb": 50,     # Telegram limit
#     "include_recommendations": True  # Add action recommendations
# }

# ===================== OPTIONAL EMAIL ALERTS =====================
SEND_EMAIL = True

EMAIL_CONFIG = {
    "smtp_server": "smtp.gmail.com",
    "smtp_port": 587,
    "from_email": "your email",
    "password": "your mail app password",
    "to_email": "your another email",
    "include_cloudinary_link": True  # Include video link in email
}

# ===================== STORAGE CLEANUP =====================
# Automatically clean up old local files
AUTO_CLEANUP_LOCAL = True
KEEP_LOCAL_DAYS = 7  # Delete local videos older than this (if uploaded to cloud)

# ===================== LOGGING =====================
LOG_UPLOADS = True  # Log all upload attempts
LOG_FILE = "logs/cloudinary_uploads.log"
