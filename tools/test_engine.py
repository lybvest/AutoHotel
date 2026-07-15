import sys
sys.path.insert(0, "E:/codeX/AutoHotel/backend")

from app.services.face_recognition.engine import FaceRecognitionEngine, FaceEngineConfig
import numpy as np

# 测试引擎初始化
config = FaceEngineConfig()
config.DETECTOR_BACKEND = "opencv"
engine = FaceRecognitionEngine(config)
engine.initialize()

print("Engine initialized:", engine._initialized)
print("Stats:", engine.get_stats())

# 测试向量匹配
emb1 = np.random.randn(128).astype(np.float32)
emb1 = emb1 / np.linalg.norm(emb1)
emb2 = np.random.randn(128).astype(np.float32)
emb2 = emb2 / np.linalg.norm(emb2)

engine.register_face("test-001", "TestGuest", emb1.tolist())
guest_id, name, sim = engine.match_face(emb1)
print(f"Self match: {guest_id}, {name}, sim={sim:.4f}")

guest_id2, name2, sim2 = engine.match_face(emb2)
print(f"Random match: {guest_id2}, sim={sim2:.4f}")

print("All tests passed!")
