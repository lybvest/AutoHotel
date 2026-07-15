import sys
import numpy as np
import cv2

print("cv2 version:", cv2.__version__)

# 测试 OpenCV 内置 Haar Cascade 人脸检测
face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
print("Haar cascade loaded OK")

# 创建测试图像
img = np.zeros((480, 640, 3), dtype=np.uint8)
# 在中间画一个简单的"人脸"形状
cv2.circle(img, (320, 240), 100, (200, 200, 200), -1)
cv2.circle(img, (280, 210), 15, (100, 100, 100), -1)
cv2.circle(img, (360, 210), 15, (100, 100, 100), -1)
cv2.ellipse(img, (320, 270), (30, 15), 0, 0, 180, (80, 80, 80), -1)

# 检测
gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
faces = face_cascade.detectMultiScale(gray, 1.1, 3)
print(f"Detected {len(faces)} faces (test image, may be 0)")

# 测试 deepface 的 opencv 后端
from deepface import DeepFace
print("deepface import OK")

# 尝试 extract_faces with opencv backend
try:
    face_objs = DeepFace.extract_faces(
        img_path=img,
        detector_backend="opencv",
        enforce_detection=False
    )
    print(f"deepface opencv extract_faces: {len(face_objs)} faces")
    print("deepface + opencv backend works!")
except Exception as e:
    print(f"deepface extract_faces error: {e}")

print("All tests done")
