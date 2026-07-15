import sys
import numpy as np
import cv2

# 创建测试图像
img = np.zeros((480, 640, 3), dtype=np.uint8)
cv2.circle(img, (320, 240), 100, (200, 200, 200), -1)
cv2.circle(img, (280, 210), 15, (100, 100, 100), -1)
cv2.circle(img, (360, 210), 15, (100, 100, 100), -1)

from deepface import DeepFace

# 尝试用不同模型提取特征
models = ["VGG-Face", "Facenet", "Facenet512", "ArcFace", "DeepFace", "OpenFace", "DeepID"]
for model in models:
    try:
        emb = DeepFace.represent(
            img_path=img,
            model_name=model,
            detector_backend="opencv",
            enforce_detection=False
        )
        if emb:
            print(f"{model}: OK, dim={len(emb[0]['embedding'])}")
        else:
            print(f"{model}: No embedding returned")
    except Exception as e:
        print(f"{model}: ERROR - {str(e)[:100]}")
