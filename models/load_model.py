# models/load_model.py
from ultralytics import YOLO
import torch
import os
import config

# ---------------- CONFIG ----------------
# Use model path from config.py if available
MODEL_PATH = getattr(config, "YOLO_MODEL_PATH", os.path.join(os.path.dirname(__file__), "yolov8n.pt"))
LABELS_PATH = os.path.join(os.path.dirname(__file__), "labels.txt")

def load_yolo_model(conf=0.35):
    """
    Load YOLOv8 model with GPU support if available.
    Returns:
        model  -> YOLO object
        labels -> list of label names
    """
    # Check if model file exists
    if not os.path.exists(MODEL_PATH):
        raise FileNotFoundError(f"❌ Model file not found: {MODEL_PATH}")

    # Auto-select device
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    print(f"🚀 Loading YOLO model on {device.upper()} ({os.path.basename(MODEL_PATH)})")

    # Load YOLO model
    model = YOLO(MODEL_PATH)
    model.to(device)

    # Set confidence
    model.conf = conf

    # Load labels if available
    labels = []
    if os.path.exists(LABELS_PATH):
        with open(LABELS_PATH, "r") as f:
            labels = [line.strip() for line in f if line.strip()]
    else:
        # Fallback: use built-in YOLO class names
        labels = model.names

    print(f"✅ YOLO model loaded successfully ({len(labels)} labels).")
    return model, labels
