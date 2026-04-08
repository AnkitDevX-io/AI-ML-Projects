# model.py
from ultralytics import YOLO
import os

# Path to your pretrained YOLO model inside /models
MODEL_PATH = os.path.join(os.path.dirname(__file__), "models", "yolov8n.pt")
LABELS_PATH = os.path.join(os.path.dirname(__file__), "models", "labels.txt")

def load_yolo_model(conf_threshold=0.35):
    """
    Load YOLOv8 model and its labels.
    Returns: model, labels(list)
    """
    if not os.path.exists(MODEL_PATH):
        raise FileNotFoundError(f"Model not found: {MODEL_PATH}")

    model = YOLO(MODEL_PATH)

    labels = []
    if os.path.exists(LABELS_PATH):
        with open(LABELS_PATH, 'r') as f:
            labels = [line.strip() for line in f.readlines() if line.strip()]

    print(f"✅ YOLOv8 model loaded with {len(labels)} labels.")
    return model, labels


def detect_objects(model, frame, conf_threshold=0.35):
    """
    Run YOLO object detection on a given frame.
    Returns: list of detections [ (label, confidence, (x1,y1,x2,y2)) ]
    """
    results = model(frame, conf=conf_threshold)
    detections = []
    for r in results:
        boxes = r.boxes
        for box in boxes:
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            cls = int(box.cls[0])
            conf = float(box.conf[0])
            label = model.names[cls] if hasattr(model, "names") else str(cls)
            detections.append((label, conf, (x1, y1, x2, y2)))
    return detections
