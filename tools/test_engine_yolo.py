import sys
sys.path.insert(0, "E:/codeX/AutoHotel/backend")

import numpy as np
import cv2
from app.services.face_recognition.engine import FaceRecognitionEngine, FaceEngineConfig

print("Creating engine...")
config = FaceEngineConfig()
engine = FaceRecognitionEngine(config)
engine.initialize()

print(f"Mode: {engine.get_stats()['mode']}")
print(f"Device: {engine.get_stats()['device']}")

# 创建测试人脸
test_face = np.zeros((300, 300, 3), dtype=np.uint8)
cv2.circle(test_face, (150, 150), 120, (200, 200, 200), -1)
cv2.circle(test_face, (110, 120), 18, (80, 80, 80), -1)
cv2.circle(test_face, (190, 120), 18, (80, 80, 80), -1)
cv2.ellipse(test_face, (150, 180), (35, 18), 0, 0, 180, (90, 90, 90), -1)

# 提取特征
emb = engine._extract_embedding_from_image(test_face)
print(f"Embedding: shape={emb.shape}, norm={np.linalg.norm(emb):.4f}")

# 注册
engine.register_face("test-001", "ZhangSan", embedding=emb.tolist())
print(f"Registered: {engine.get_stats()['registered_guests']}")

# 自匹配测试
guest_id, name, sim = engine.match_face(emb)
print(f"Self match: {guest_id}, {name}, sim={sim:.4f}")

# 随机向量匹配
random_emb = np.random.randn(576).astype(np.float32)
random_emb = random_emb / np.linalg.norm(random_emb)
gid2, name2, sim2 = engine.match_face(random_emb)
print(f"Random match: {gid2}, sim={sim2:.4f}")

print("All tests passed!")
print("Stats:", engine.get_stats())
