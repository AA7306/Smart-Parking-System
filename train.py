
from pathlib import Path
from ultralytics import YOLO

# Project directory
BASE_DIR = Path(__file__).resolve().parent

# Load pretrained YOLOv8 Nano model
model = YOLO("yolov8n.pt")

# Train on parking car dataset
model.train(
    data=str(BASE_DIR / "data.yaml"),
    epochs=80,
    imgsz=640,
    batch=8,
    workers=4
)
