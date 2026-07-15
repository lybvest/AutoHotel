"""
人脸识别引擎 —— 深度学习版 (YOLO + MobileNetV3)
运行环境: obb_tracking conda

模型:
  - YOLOv8n-face.pt (6MB)  — 人脸检测
  - MobileNetV3 Small (9.8MB) — 特征提取 (576-dim)
  - 余弦相似度匹配
"""
import os
import json
import time
import hashlib
from loguru import logger
import threading
from pathlib import Path
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, List, Tuple
from dataclasses import dataclass, field

import numpy as np
import cv2
import torch
import torchvision.transforms as T
import torchvision.models as models

# ── 配置 ──────────────────────────────────────────────

class FaceEngineConfig:
    SIMILARITY_THRESHOLD: float = 0.50
    DETECTION_INTERVAL: int = 5
    MIN_FACE_SIZE: int = 40
    YOLO_CONFIDENCE: float = 0.4
    YOLO_IOU: float = 0.5
    STRANGER_COOLDOWN: int = 30
    SNAPSHOT_DIR: str = "E:/codeX/AutoHotel/backend/data/snapshots"
    MODEL_DIR: str = "E:/codeX/AutoHotel/backend/data/models"
    YOLO_MODEL: str = "yolov8n-face.pt"
    EMBEDDING_DIM: int = 576
    FACE_INPUT_SIZE: int = 224

# ── 数据结构 ──────────────────────────────────────────

@dataclass
class DetectedFace:
    bbox: Tuple[int, int, int, int]
    confidence: float
    face_roi: Optional[np.ndarray] = None
    embedding: Optional[np.ndarray] = None
    guest_id: Optional[str] = None
    guest_name: Optional[str] = None
    is_stranger: bool = True
    stranger_label: Optional[str] = None

@dataclass
class TrackedPerson:
    track_id: str
    first_seen: datetime
    last_seen: datetime
    guest_id: Optional[str] = None
    stranger_label: Optional[str] = None
    camera_id: str = ""
    trajectory: List[dict] = field(default_factory=list)


# ── 人脸识别引擎 ──────────────────────────────────────

class FaceRecognitionEngine:

    def __init__(self, config: FaceEngineConfig = None):
        self.config = config or FaceEngineConfig()
        self._yolo_model = None
        self._embedding_model = None
        self._transform = None
        self._device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self._known_embeddings: Dict[str, np.ndarray] = {}  # guest_id -> embedding
        self._guest_names: Dict[str, str] = {}
        self._stranger_cooldowns: Dict[str, float] = {}
        self._tracked: Dict[str, TrackedPerson] = {}
        self._stranger_counter = 0
        self._lock = threading.Lock()
        self._initialized = False
        self._frame_count = 0
        self._detection_count = 0
        self._start_time = None

        Path(self.config.SNAPSHOT_DIR).mkdir(parents=True, exist_ok=True)
        Path(self.config.MODEL_DIR).mkdir(parents=True, exist_ok=True)

    # ── 初始化 ──

    def initialize(self):
        if self._initialized:
            return

        self._start_time = datetime.now(timezone(timedelta(hours=8)))
        logger.info(f"初始化人脸识别引擎 (设备: {self._device})...")

        # 加载 YOLO 人脸检测模型
        yolo_path = os.path.join(self.config.MODEL_DIR, self.config.YOLO_MODEL)
        if not os.path.exists(yolo_path):
            raise FileNotFoundError(f"YOLO模型未找到: {yolo_path}，请先运行 download_model.py")

        from ultralytics import YOLO
        self._yolo_model = YOLO(yolo_path)
        logger.info(f"YOLO 人脸检测模型加载成功: {yolo_path}")

        # 加载 MobileNetV3 特征提取模型
        self._embedding_model = models.mobilenet_v3_small(weights="DEFAULT")
        self._embedding_model.classifier = torch.nn.Identity()  # 去掉分类头
        self._embedding_model.eval()
        self._embedding_model.to(self._device)
        logger.info("MobileNetV3 特征提取模型加载成功 (576-dim)")

        # 图像预处理
        self._transform = T.Compose([
            T.ToPILImage(),
            T.Resize((self.config.FACE_INPUT_SIZE, self.config.FACE_INPUT_SIZE)),
            T.ToTensor(),
            T.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
        ])

        self._initialized = True
        logger.info(f"人脸识别引擎初始化完成 (已注册 {len(self._guest_names)} 人)")

    # ── 已知人脸管理 ──

    def register_face(self, guest_id: str, name: str,
                      face_image: np.ndarray = None,
                      embedding: List[float] = None):
        with self._lock:
            if embedding is not None:
                self._known_embeddings[guest_id] = np.array(embedding)
                self._guest_names[guest_id] = name
                logger.info(f"注册人脸: {name} ({guest_id})")
                return

            if face_image is not None:
                emb = self._extract_embedding_from_image(face_image)
                if emb is not None:
                    self._known_embeddings[guest_id] = emb
                    self._guest_names[guest_id] = name
                    logger.info(f"注册人脸: {name} ({guest_id})")

    def remove_face(self, guest_id: str):
        with self._lock:
            self._known_embeddings.pop(guest_id, None)
            self._guest_names.pop(guest_id, None)

    def load_known_faces(self, guests: List[dict]):
        count = 0
        for g in guests:
            try:
                if g.get("face_encoding"):
                    emb = json.loads(g["face_encoding"]) if isinstance(g["face_encoding"], str) else g["face_encoding"]
                    self.register_face(g["id"], g.get("name", "Unknown"), embedding=emb)
                    count += 1
                elif g.get("face_image_path") and os.path.exists(g["face_image_path"]):
                    img = cv2.imread(g["face_image_path"])
                    if img is not None:
                        self.register_face(g["id"], g.get("name", "Unknown"), face_image=img)
                        count += 1
            except Exception as e:
                logger.warning(f"加载人脸 {g.get('id')} 失败: {e}")
        if count > 0:
            logger.info(f"批量加载了 {count} 个已知人脸")

    # ── 核心检测 (YOLO) ──

    def detect_faces(self, frame: np.ndarray) -> List[DetectedFace]:
        if not self._initialized:
            self.initialize()

        self._frame_count += 1
        faces = []

        try:
            results = self._yolo_model(
                frame,
                conf=self.config.YOLO_CONFIDENCE,
                iou=self.config.YOLO_IOU,
                verbose=False
            )

            for result in results:
                if result.boxes is None:
                    continue
                boxes = result.boxes.xyxy.cpu().numpy()
                confs = result.boxes.conf.cpu().numpy()

                for box, conf in zip(boxes, confs):
                    x1, y1, x2, y2 = box.astype(int)
                    w, h = x2 - x1, y2 - y1
                    if w < self.config.MIN_FACE_SIZE or h < self.config.MIN_FACE_SIZE:
                        continue

                    face_roi = frame[y1:y2, x1:x2].copy()
                    faces.append(DetectedFace(
                        bbox=(x1, y1, w, h),
                        confidence=float(conf),
                        face_roi=face_roi
                    ))

        except Exception as e:
            logger.error(f"YOLO检测异常: {e}")

        self._detection_count += len(faces)
        return faces

    # ── 特征提取 (MobileNetV3) ──

    def extract_embedding(self, frame: np.ndarray, face: DetectedFace) -> Optional[np.ndarray]:
        if face.face_roi is None or face.face_roi.size == 0:
            return None
        return self._extract_embedding_from_image(face.face_roi)

    def _extract_embedding_from_image(self, img: np.ndarray) -> Optional[np.ndarray]:
        try:
            if img.shape[0] < 10 or img.shape[1] < 10:
                return None
            img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB) if len(img.shape) == 3 else img
            tensor = self._transform(img_rgb).unsqueeze(0).to(self._device)
            with torch.no_grad():
                embedding = self._embedding_model(tensor)
                embedding = embedding.cpu().numpy().flatten()
                embedding = embedding / (np.linalg.norm(embedding) + 1e-10)
            return embedding
        except Exception as e:
            logger.debug(f"特征提取异常: {e}")
            return None

    # ── 人脸匹配 ──

    def match_face(self, embedding: np.ndarray) -> Tuple[Optional[str], Optional[str], float]:
        if not self._known_embeddings:
            return None, None, 0.0

        best_id = None
        best_name = None
        best_sim = 0.0

        with self._lock:
            for guest_id, known_emb in self._known_embeddings.items():
                sim = float(np.dot(embedding, known_emb))
                if sim > best_sim:
                    best_sim = sim
                    best_id = guest_id
                    best_name = self._guest_names.get(guest_id, "Unknown")

        if best_sim >= self.config.SIMILARITY_THRESHOLD:
            return best_id, best_name, best_sim
        return None, None, best_sim

    # ── 陌生人管理 ──

    def get_stranger_label(self) -> str:
        self._stranger_counter += 1
        return f"STR-{self._stranger_counter:04d}"

    def should_alert_stranger(self, embedding: np.ndarray) -> bool:
        emb_hash = hashlib.md5(embedding.tobytes()).hexdigest()
        now = time.time()
        if emb_hash in self._stranger_cooldowns:
            if now - self._stranger_cooldowns[emb_hash] < self.config.STRANGER_COOLDOWN:
                return False
        self._stranger_cooldowns[emb_hash] = now
        return True

    # ── 人员跟踪 ──

    def update_tracking(self, track_id: str, camera_id: str,
                        embedding: np.ndarray, guest_id: Optional[str],
                        stranger_label: Optional[str]):
        now = datetime.now(timezone(timedelta(hours=8)))
        if track_id not in self._tracked:
            self._tracked[track_id] = TrackedPerson(
                track_id=track_id, first_seen=now, last_seen=now,
                guest_id=guest_id, stranger_label=stranger_label,
                camera_id=camera_id
            )
        else:
            person = self._tracked[track_id]
            person.last_seen = now
            if guest_id:
                person.guest_id = guest_id

        self._tracked[track_id].trajectory.append({
            "camera_id": camera_id, "timestamp": now.isoformat(),
            "guest_id": guest_id, "stranger_label": stranger_label
        })

    # ── 快照保存 ──

    def save_snapshot(self, frame: np.ndarray, face: DetectedFace, label: str) -> str:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        filename = f"{label}_{timestamp}.jpg"
        filepath = os.path.join(self.config.SNAPSHOT_DIR, filename)
        x, y, w, h = face.bbox
        display = frame.copy()
        color = (0, 255, 0) if face.guest_id else (0, 0, 255)
        cv2.rectangle(display, (x, y), (x + w, y + h), color, 2)
        cv2.putText(display, label, (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
        cv2.imwrite(filepath, display)
        return filepath

    # ── 统计 ──

    def get_stats(self) -> dict:
        uptime = (datetime.now(timezone(timedelta(hours=8))) - self._start_time).total_seconds() if self._start_time else 0
        return {
            "known_faces_count": len(self._guest_names),
            "tracked_persons": len(self._tracked),
            "stranger_counter": self._stranger_counter,
            "initialized": self._initialized,
            "mode": "yolo+mobilenet",
            "embedding_dim": self.config.EMBEDDING_DIM,
            "device": str(self._device),
            "frame_count": self._frame_count,
            "detection_count": self._detection_count,
            "uptime_seconds": uptime,
            "registered_guests": list(self._guest_names.values())
        }


face_engine = FaceRecognitionEngine()
