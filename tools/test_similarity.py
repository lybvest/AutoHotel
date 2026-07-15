import sys
sys.path.insert(0, "E:/codeX/AutoHotel/backend")
import numpy as np

emb1 = np.random.randn(576).astype(np.float32)
emb1 = emb1 / np.linalg.norm(emb1)

# 测试不同噪声水平的相似度
for noise in [0.005, 0.01, 0.02, 0.05, 0.1, 0.2]:
    emb2 = emb1 + np.random.randn(576).astype(np.float32) * noise
    emb2 = emb2 / np.linalg.norm(emb2)
    sim = float(np.dot(emb1, emb2))
    print(f"Noise={noise:.3f}: similarity={sim:.4f}")

# 随机向量的相似度
emb3 = np.random.randn(576).astype(np.float32)
emb3 = emb3 / np.linalg.norm(emb3)
sim_rand = float(np.dot(emb1, emb3))
print(f"Random: similarity={sim_rand:.4f}")
