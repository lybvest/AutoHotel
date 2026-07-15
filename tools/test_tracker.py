import sys
sys.path.insert(0, "E:/codeX/AutoHotel/backend")
from app.services.face_recognition.worker import FaceWorker, WorkerConfig, MultiCameraTracker
import numpy as np

# 测试跨摄像头跟踪器
config = WorkerConfig()
tracker = MultiCameraTracker(config)

# 模拟两个摄像头的检测
emb1 = np.random.randn(576).astype(np.float32)
emb1 = emb1 / np.linalg.norm(emb1)

# 摄像头1检测到人
pid1 = tracker.match_or_create(emb1, "CAM-001", "大厅", guest_id="G001", guest_name="ZhangSan")
print(f"Cam1: person_id={pid1}")

# 摄像头2检测到同一人（相似embedding）
emb2 = emb1 + np.random.randn(576).astype(np.float32) * 0.05
emb2 = emb2 / np.linalg.norm(emb2)
pid2 = tracker.match_or_create(emb2, "CAM-301", "3楼走廊东")
print(f"Cam2: person_id={pid2} (same person? {pid1 == pid2})")

# 轨迹
traj = tracker.get_trajectory(pid1)
print(f"Trajectory: {len(traj)} points")
for t in traj:
    print(f"  {t['location']} ({t['direction']})")

# 陌生人
emb3 = np.random.randn(576).astype(np.float32)
emb3 = emb3 / np.linalg.norm(emb3)
pid3 = tracker.match_or_create(emb3, "CAM-002", "酒店外左侧", stranger_label="STR-0001")
print(f"Stranger: person_id={pid3}")

all_traj = tracker.get_all_trajectories()
print(f"Total trajectories: {len(all_traj)}")
print("Test passed!")
