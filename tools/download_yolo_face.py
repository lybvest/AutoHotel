from ultralytics import YOLO
print("Downloading YOLOv8n-face model...")
model = YOLO("yolov8n-face.pt")
print("YOLO face model downloaded OK")
print("Model:", model.ckpt_path if hasattr(model, "ckpt_path") else "OK")
