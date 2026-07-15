import sys
sys.path.insert(0, "E:/codeX/AutoHotel/backend")
from app.services.face_recognition.worker import FaceWorker, WorkerConfig

config = WorkerConfig()
config.CAMERAS = []
worker = FaceWorker(config)
worker.start()
import time
time.sleep(2)
stats = worker.get_stats()
print("Worker stats:", stats["engine"]["mode"])
print("Known faces:", stats["engine"]["known_faces_count"])
worker.stop()
print("Worker test OK")
