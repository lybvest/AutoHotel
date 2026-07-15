import sys
sys.path.insert(0, "E:/codeX/AutoHotel/backend")
from app.services.face_recognition.worker import FaceWorker, WorkerConfig
import time

config = WorkerConfig()
config.CAMERAS = []
worker = FaceWorker(config, no_display=True)
worker.start()
time.sleep(3)
stats = worker.get_stats()
print(f"Mode: {stats['engine']['mode']}")
print(f"Tracker: {stats['tracker']}")
print(f"Cameras: {len(stats['cameras'])}")
worker.stop()
print("Worker test OK")
