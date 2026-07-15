import torch
print("Downloading YOLOv5 face model via torch.hub...")
model = torch.hub.load("ultralytics/yolov5", "yolov5s", pretrained=True)
print("Model downloaded OK")
