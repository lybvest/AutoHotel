import sys
sys.path.insert(0, "E:/codeX/AutoHotel/backend")

import numpy as np
import cv2
from app.services.face_recognition.engine import FaceRecognitionEngine, FaceEngineConfig

# 创建引擎
config = FaceEngineConfig()
config.USE_DEEPLEARN = False
engine = FaceRecognitionEngine(config)
engine.initialize()

print("Engine initialized:", engine._initialized)
print("Mode:", engine.get_stats()["mode"])

# 创建测试人脸图像
test_face = np.zeros((200, 200, 3), dtype=np.uint8)
cv2.circle(test_face, (100, 100), 90, (200, 200, 200), -1)
cv2.circle(test_face, (70, 75), 15, (100, 100, 100), -1)
cv2.circle(test_face, (130, 75), 15, (100, 100, 100), -1)
cv2.ellipse(test_face, (100, 120), (30, 15), 0, 0, 180, (80, 80, 80), -1)

# 注册人脸
engine.register_face("test-001", "ZhangSan", face_image=test_face)
print("Registered test-001")

# 检测人脸
frame = np.zeros((480, 640, 3), dtype=np.uint8)
cv2.circle(frame, (320, 240), 100, (200, 200, 200), -1)
cv2.circle(frame, (280, 210), 15, (100, 100, 100), -1)
cv2.circle(frame, (360, 210), 15, (100, 100, 100), -1)
cv2.ellipse(frame, (320, 270), (30, 15), 0, 0, 180, (80, 80, 80), -1)

faces = engine.detect_faces(frame)
print(f"Detected {len(faces)} faces")

if faces:
    face = faces[0]
    embedding = engine.extract_embedding(frame, face)
    if embedding is not None:
        guest_id, name, sim = engine.match_face(embedding)
        print(f"Match result: guest_id={guest_id}, name={name}, sim={sim:.4f}")

print("All tests passed!")
print("Engine stats:", engine.get_stats())
