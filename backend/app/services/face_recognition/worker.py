"""
人脸识别 Worker —— 独立运行的视频流处理进程
运行环境: obb_tracking conda

功能:
  - 实时显示窗口 (摄像头画面 + 人脸框 + 姓名标签)
  - 多摄像头人脸检测与识别
  - 跨摄像头人员重识别 (Re-ID)
  - 轨迹跟踪与还原
  - 实时推送检测结果到后端

用法:
  python worker.py [--api URL] [--camera INDEX] [--no-camera] [--no-display]
"""
import os
import sys
import json
import time
from loguru import logger
import threading
import queue
from pathlib import Path
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Tuple
from collections import defaultdict

import cv2
import numpy as np
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

from app.services.face_recognition.engine import (
    FaceRecognitionEngine, FaceEngineConfig, DetectedFace
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
# ═══════════════════════════════════════════════════════════════
# 配置
# ═══════════════════════════════════════════════════════════════

class WorkerConfig:
    BACKEND_URL = os.environ.get("AUTOHOTEL_API", "http://localhost:8000/api")
    BACKEND_TOKEN = os.environ.get("AUTOHOTEL_TOKEN", "")
    CAMERAS = [{"id": "CAM-000", "location": "本地摄像头", "source": 0}]
    RTSP_CAMERAS = []
    FRAME_WIDTH = 640
    FRAME_HEIGHT = 480
    DISPLAY_WIDTH = 960
    DISPLAY_HEIGHT = 540
    FPS_TARGET = 10
    DETECTION_INTERVAL = 5
    API_TIMEOUT = 5
    RETRY_INTERVAL = 10
    HEARTBEAT_INTERVAL = 15
    # 跨摄像头重识别阈值
    REID_SIMILARITY_THRESHOLD: float = 0.50
    # 轨迹推送间隔 (秒)
    TRAJECTORY_PUSH_INTERVAL: int = 5
    # 轨迹最大保留时间 (秒)
    TRAJECTORY_MAX_AGE: int = 3600


# ═══════════════════════════════════════════════════════════════
# 跨摄像头人员跟踪器
# ═══════════════════════════════════════════════════════════════

class PersonIdentity:
    """跨摄像头的统一人员身份"""
    def __init__(self, person_id: str, first_embedding: np.ndarray,
                 first_camera: str, first_location: str):
        self.person_id = person_id
        self.guest_id: Optional[str] = None
        self.guest_name: Optional[str] = None
        self.stranger_label: Optional[str] = None
        self.embeddings: List[np.ndarray] = [first_embedding]
        self.last_seen: datetime = datetime.now(timezone(timedelta(hours=8)))
        self.first_seen: datetime = datetime.now(timezone(timedelta(hours=8)))
        self.trajectory: List[dict] = []  # [{camera_id, location, timestamp, direction}]
        self.current_camera: str = first_camera
        self.appearances: int = 0

    def update(self, embedding: np.ndarray, camera_id: str, location: str):
        self.embeddings.append(embedding)
        if len(self.embeddings) > 10:
            self.embeddings = self.embeddings[-10:]
        self.last_seen = datetime.now(timezone(timedelta(hours=8)))

        # 记录轨迹
        prev_camera = self.current_camera
        if camera_id != prev_camera:
            direction = self._infer_direction(prev_camera, camera_id, location)
            self.trajectory.append({
                "camera_id": camera_id,
                "location": location,
                "timestamp": datetime.now(timezone(timedelta(hours=8))).isoformat(),
                "direction": direction,
                "from_camera": prev_camera
            })
        self.current_camera = camera_id
        self.appearances += 1

    def _infer_direction(self, from_cam: str, to_cam: str, location: str) -> str:
        """推断移动方向"""
        if "外" in location:
            return "enter" if from_cam != to_cam else "outside"
        if "大厅" in location:
            return "lobby"
        if "楼" in location:
            return "upstairs" if int(location[0]) >= 3 else "downstairs"
        return "move"

    def get_avg_embedding(self) -> np.ndarray:
        avg = np.mean(self.embeddings, axis=0)
        return avg / (np.linalg.norm(avg) + 1e-10)


class MultiCameraTracker:
    """跨摄像头人员跟踪器"""

    def __init__(self, config: WorkerConfig):
        self.config = config
        self.persons: Dict[str, PersonIdentity] = {}  # person_id -> identity
        self._person_counter = 0
        self._lock = threading.Lock()

    def match_or_create(self, embedding: np.ndarray, camera_id: str,
                        location: str, guest_id: Optional[str] = None,
                        guest_name: Optional[str] = None,
                        stranger_label: Optional[str] = None) -> str:
        """
        匹配已有身份或创建新身份
        返回 person_id
        """
        with self._lock:
            # 1. 如果已识别到客人，优先用 guest_id 匹配
            if guest_id:
                for pid, person in self.persons.items():
                    if person.guest_id == guest_id:
                        person.update(embedding, camera_id, location)
                        person.guest_name = guest_name
                        return pid

            # 2. 用 embedding 相似度匹配
            best_pid = None
            best_sim = 0.0
            for pid, person in self.persons.items():
                sim = float(np.dot(embedding, person.get_avg_embedding()))
                if sim > best_sim:
                    best_sim = sim
                    best_pid = pid

            if best_pid and best_sim >= self.config.REID_SIMILARITY_THRESHOLD:
                person = self.persons[best_pid]
                person.update(embedding, camera_id, location)
                if guest_id and not person.guest_id:
                    person.guest_id = guest_id
                    person.guest_name = guest_name
                return best_pid

            # 3. 创建新身份
            self._person_counter += 1
            pid = f"PID-{self._person_counter:04d}"
            person = PersonIdentity(pid, embedding, camera_id, location)
            person.guest_id = guest_id
            person.guest_name = guest_name
            person.stranger_label = stranger_label
            person.trajectory.append({
                "camera_id": camera_id,
                "location": location,
                "timestamp": datetime.now(timezone(timedelta(hours=8))).isoformat(),
                "direction": "first_seen",
                "from_camera": ""
            })
            self.persons[pid] = person
            return pid

    def get_person(self, person_id: str) -> Optional[PersonIdentity]:
        return self.persons.get(person_id)

    def get_active_persons(self, max_age: int = 60) -> List[PersonIdentity]:
        """获取最近活跃的人员"""
        now = datetime.now(timezone(timedelta(hours=8)))
        return [p for p in self.persons.values()
                if (now - p.last_seen).total_seconds() < max_age]

    def get_trajectory(self, person_id: str) -> List[dict]:
        person = self.persons.get(person_id)
        return person.trajectory if person else []

    def get_all_trajectories(self) -> List[dict]:
        results = []
        for pid, person in self.persons.items():
            results.append({
                "person_id": pid,
                "guest_id": person.guest_id,
                "guest_name": person.guest_name,
                "stranger_label": person.stranger_label,
                "first_seen": person.first_seen.isoformat(),
                "last_seen": person.last_seen.isoformat(),
                "appearances": person.appearances,
                "trajectory": person.trajectory
            })
        return results

    def cleanup_old(self, max_age: int = 3600):
        now = datetime.now(timezone(timedelta(hours=8)))
        with self._lock:
            expired = [pid for pid, p in self.persons.items()
                       if (now - p.last_seen).total_seconds() > max_age]
            for pid in expired:
                del self.persons[pid]
            if expired:
                logger.debug(f"清理了 {len(expired)} 个过期人员")


# ═══════════════════════════════════════════════════════════════
# 单路摄像头处理器
# ═══════════════════════════════════════════════════════════════

class CameraProcessor:
    def __init__(self, camera: dict, engine: FaceRecognitionEngine,
                 config: WorkerConfig, tracker: MultiCameraTracker,
                 display_queue: queue.Queue):
        self.camera = camera
        self.engine = engine
        self.config = config
        self.tracker = tracker
        self.display_queue = display_queue
        self.cap: Optional[cv2.VideoCapture] = None
        self.running = False
        self.frame_count = 0
        self.fps = 0
        self._fps_timer = time.time()
        self.thread: Optional[threading.Thread] = None
        self._last_detections: List[dict] = []

    def open(self) -> bool:
        source = self.camera["source"]
        logger.info(f"打开摄像头 [{self.camera['id']}]: {source}")
        if isinstance(source, int):
            self.cap = cv2.VideoCapture(source, cv2.CAP_DSHOW)
        else:
            self.cap = cv2.VideoCapture(source)
        if not self.cap.isOpened():
            logger.error(f"无法打开摄像头 [{self.camera['id']}]")
            return False
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.config.FRAME_WIDTH)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.config.FRAME_HEIGHT)
        self.cap.set(cv2.CAP_PROP_FPS, self.config.FPS_TARGET)
        return True

    def start(self):
        if not self.open():
            return
        self.running = True
        self.thread = threading.Thread(target=self._process_loop, daemon=True)
        self.thread.start()
        logger.info(f"摄像头 [{self.camera['id']}] 处理线程已启动")

    def stop(self):
        self.running = False
        if self.thread:
            self.thread.join(timeout=5)
        if self.cap:
            self.cap.release()

    def _process_loop(self):
        while self.running:
            try:
                if self.cap is None or not self.cap.isOpened():
                    logger.warning(f"摄像头 [{self.camera['id']}] 断开重连...")
                    time.sleep(self.config.RETRY_INTERVAL)
                    self.open()
                    continue

                ret, frame = self.cap.read()
                if not ret or frame is None:
                    time.sleep(0.1)
                    continue

                self.frame_count += 1

                # FPS 计算
                now = time.time()
                if now - self._fps_timer >= 1.0:
                    self.fps = self.frame_count / (now - self._fps_timer)
                    self._fps_timer = now

                # 跳帧检测
                if self.frame_count % self.config.DETECTION_INTERVAL != 0:
                    # 仍然发送用于显示
                    self._send_display(frame, [])
                    continue

                # 检测 + 识别
                detections = self._process_frame(frame)
                self._send_display(frame, detections)

            except Exception as e:
                logger.error(f"摄像头 [{self.camera['id']}] 异常: {e}")
                time.sleep(1)

    def _process_frame(self, frame: np.ndarray) -> List[dict]:
        faces = self.engine.detect_faces(frame)
        detections = []

        for face in faces:
            embedding = self.engine.extract_embedding(frame, face)
            if embedding is None:
                continue

            guest_id, guest_name, similarity = self.engine.match_face(embedding)

            if guest_id:
                face.guest_id = guest_id
                face.guest_name = guest_name
                face.is_stranger = False
            else:
                if self.engine.should_alert_stranger(embedding):
                    face.stranger_label = self.engine.get_stranger_label()
                    logger.info(f"陌生人: {face.stranger_label} @ {self.camera['location']}")

            # 跨摄像头跟踪
            person_id = self.tracker.match_or_create(
                embedding, self.camera["id"], self.camera["location"],
                guest_id, guest_name, face.stranger_label
            )

            label = (guest_name or face.stranger_label or f"PID:{person_id[-4:]}")
            snapshot_path = self.engine.save_snapshot(frame, face, label)

            # 推送到后端
            self._push_detection(face, snapshot_path, similarity, person_id)

            detections.append({
                "bbox": face.bbox,
                "label": label,
                "guest_id": guest_id,
                "is_stranger": face.is_stranger,
                "confidence": face.confidence,
                "similarity": similarity,
                "person_id": person_id
            })

        self._last_detections = detections
        return detections

    def _push_detection(self, face: DetectedFace, snapshot_path: str,
                        similarity: float, person_id: str):
        try:
            payload = {
                "camera_id": self.camera["id"],
                "camera_location": self.camera["location"],
                "guest_id": face.guest_id,
                "guest_name": face.guest_name,
                "stranger_label": face.stranger_label,
                "is_stranger": face.is_stranger,
                "confidence": face.confidence,
                "similarity": round(similarity, 4),
                "snapshot_path": snapshot_path,
                "timestamp": datetime.now(timezone(timedelta(hours=8))).isoformat(),
                "bbox": list(face.bbox),
                "person_id": person_id
            }
            headers = {"Content-Type": "application/json"}
            if self.config.BACKEND_TOKEN:
                headers["Authorization"] = f"Bearer {self.config.BACKEND_TOKEN}"
            requests.post(
                f"{self.config.BACKEND_URL}/face-recognition/detection",
                json=payload, headers=headers, timeout=self.config.API_TIMEOUT
            )
        except requests.exceptions.ConnectionError:
            pass
        except Exception as e:
            logger.error(f"推送异常: {e}")

    def _send_display(self, frame: np.ndarray, detections: List[dict]):
        """发送帧到显示队列"""
        # 缩小帧用于显示
        display = cv2.resize(frame, (self.config.DISPLAY_WIDTH // 2,
                                     self.config.DISPLAY_HEIGHT // 2))
        # 画检测框
        for det in detections:
            x, y, w, h = det["bbox"]
            # 缩放到显示尺寸
            sx = self.config.DISPLAY_WIDTH // 2 / self.config.FRAME_WIDTH
            sy = self.config.DISPLAY_HEIGHT // 2 / self.config.FRAME_HEIGHT
            x, y = int(x * sx), int(y * sy)
            w, h = int(w * sx), int(h * sy)

            color = (0, 0, 255) if det["is_stranger"] else (0, 255, 0)
            cv2.rectangle(display, (x, y), (x + w, y + h), color, 2)
            cv2.putText(display, det["label"][:12], (x, y - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1)

        # 叠加摄像头信息
        cv2.putText(display, self.camera["location"], (5, 15),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        cv2.putText(display, f"FPS:{self.fps:.0f}", (5, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (200, 200, 200), 1)

        try:
            self.display_queue.put_nowait({
                "camera_id": self.camera["id"],
                "frame": display,
                "detections": detections
            })
        except queue.Full:
            pass


# ═══════════════════════════════════════════════════════════════
# 显示窗口
# ═══════════════════════════════════════════════════════════════

class DisplayWindow:
    """实时显示窗口 —— 多摄像头画面拼接"""

    def __init__(self, config: WorkerConfig, tracker: MultiCameraTracker):
        self.config = config
        self.tracker = tracker
        self.running = False
        self.thread: Optional[threading.Thread] = None
        self.display_queue = queue.Queue(maxsize=30)
        self._cam_frames: Dict[str, np.ndarray] = {}
        self._cam_detections: Dict[str, List[dict]] = {}

    def start(self):
        self.running = True
        self.thread = threading.Thread(target=self._display_loop, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False
        cv2.destroyAllWindows()

    def _display_loop(self):
        cv2.namedWindow("AutoHotel Face Recognition", cv2.WINDOW_NORMAL)
        cv2.resizeWindow("AutoHotel Face Recognition",
                         self.config.DISPLAY_WIDTH, self.config.DISPLAY_HEIGHT + 200)

        while self.running:
            # 收集显示帧
            while not self.display_queue.empty():
                try:
                    data = self.display_queue.get_nowait()
                    self._cam_frames[data["camera_id"]] = data["frame"]
                    self._cam_detections[data["camera_id"]] = data["detections"]
                except queue.Empty:
                    break

            # 构建显示画面
            canvas = self._build_canvas()
            cv2.imshow("AutoHotel Face Recognition", canvas)

            key = cv2.waitKey(30) & 0xFF
            if key == 27:  # ESC
                logger.info("用户按下 ESC，停止显示")
                self.running = False
            elif key == ord('q'):
                self.running = False

    def _build_canvas(self) -> np.ndarray:
        """构建多摄像头拼接画面"""
        cam_count = len(self._cam_frames)
        if cam_count == 0:
            return np.zeros((self.config.DISPLAY_HEIGHT + 200,
                            self.config.DISPLAY_WIDTH, 3), dtype=np.uint8)

        # 计算网格
        cols = min(cam_count, 2)
        rows = (cam_count + cols - 1) // cols
        cell_w = self.config.DISPLAY_WIDTH // cols
        cell_h = self.config.DISPLAY_HEIGHT // rows

        # 主画布
        canvas = np.zeros((self.config.DISPLAY_HEIGHT + 200,
                          self.config.DISPLAY_WIDTH, 3), dtype=np.uint8)

        # 填充摄像头画面
        for i, (cam_id, frame) in enumerate(self._cam_frames.items()):
            r, c = i // cols, i % cols
            y1, y2 = r * cell_h, (r + 1) * cell_h
            x1, x2 = c * cell_w, (c + 1) * cell_w

            resized = cv2.resize(frame, (cell_w, cell_h))
            canvas[y1:y2, x1:x2] = resized

        # 底部信息栏
        info_y = self.config.DISPLAY_HEIGHT + 10
        cv2.rectangle(canvas, (0, self.config.DISPLAY_HEIGHT),
                      (self.config.DISPLAY_WIDTH, self.config.DISPLAY_HEIGHT + 200),
                      (30, 30, 30), -1)

        # 标题
        cv2.putText(canvas, "AutoHotel - Face Recognition Monitor",
                    (10, info_y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)

        # 活跃人员列表
        active = self.tracker.get_active_persons(max_age=30)
        info_y += 25
        cv2.putText(canvas, f"Active Persons: {len(active)}",
                    (10, info_y), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (200, 200, 200), 1)

        for i, person in enumerate(active[:8]):
            info_y += 18
            name = person.guest_name or person.stranger_label or person.person_id
            cam = person.current_camera
            ago = int((datetime.now(timezone(timedelta(hours=8))) - person.last_seen).total_seconds())
            cv2.putText(canvas, f"  {name} | {cam} | {ago}s ago | {person.appearances}x",
                        (10, info_y), cv2.FONT_HERSHEY_SIMPLEX, 0.35,
                        (0, 255, 0) if person.guest_id else (100, 100, 255), 1)

        # 操作提示
        cv2.putText(canvas, "ESC/Q: Quit",
                    (self.config.DISPLAY_WIDTH - 150, self.config.DISPLAY_HEIGHT + 190),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (128, 128, 128), 1)

        return canvas


# ═══════════════════════════════════════════════════════════════
# 主控制类
# ═══════════════════════════════════════════════════════════════

class FaceWorker:
    def __init__(self, config: WorkerConfig = None, no_display: bool = False):
        self.config = config or WorkerConfig()
        self.no_display = no_display
        self.engine = FaceRecognitionEngine()
        self.tracker = MultiCameraTracker(self.config)
        self.display = DisplayWindow(self.config, self.tracker) if not no_display else None
        self.processors: List[CameraProcessor] = []
        self._running = False
        self._heartbeat_thread: Optional[threading.Thread] = None
        self._trajectory_thread: Optional[threading.Thread] = None

    def load_guests_from_api(self):
        try:
            resp = requests.get(
                f"{self.config.BACKEND_URL}/face-recognition/known-faces",
                timeout=self.config.API_TIMEOUT
            )
            if resp.status_code == 200:
                guests = resp.json()
                self.engine.load_known_faces(guests)
                logger.info(f"从API加载了 {len(guests)} 个已知人脸记录")
        except Exception as e:
            logger.debug(f"无法连接后端: {e}")

    def _heartbeat_loop(self):
        while self._running:
            try:
                stats = self.get_stats()
                resp = requests.post(
                    f"{self.config.BACKEND_URL}/face-recognition/worker/heartbeat",
                    json=stats, timeout=self.config.API_TIMEOUT
                )
                if resp.status_code == 200:
                    data = resp.json()
                    if data.get("reload"):
                        logger.info("?????????????????...")
                        self.load_guests_from_api()
            except Exception:
                pass
            time.sleep(self.config.HEARTBEAT_INTERVAL)

    def _trajectory_push_loop(self):
        """定期推送轨迹数据到后端"""
        while self._running:
            try:
                trajectories = self.tracker.get_all_trajectories()
                requests.post(
                    f"{self.config.BACKEND_URL}/face-recognition/trajectories",
                    json={"trajectories": trajectories},
                    timeout=self.config.API_TIMEOUT
                )
            except Exception:
                pass
            time.sleep(self.config.TRAJECTORY_PUSH_INTERVAL)

    def start(self):
        self._running = True
        self.engine.initialize()
        self.load_guests_from_api()

        # 启动显示窗口
        if self.display:
            self.display.start()

        # 启动心跳
        self._heartbeat_thread = threading.Thread(target=self._heartbeat_loop, daemon=True)
        self._heartbeat_thread.start()

        # 启动轨迹推送
        self._trajectory_thread = threading.Thread(target=self._trajectory_push_loop, daemon=True)
        self._trajectory_thread.start()

        # 启动摄像头
        all_cameras = self.config.CAMERAS + self.config.RTSP_CAMERAS
        display_queue = self.display.display_queue if self.display else queue.Queue()
        for cam in all_cameras:
            processor = CameraProcessor(cam, self.engine, self.config,
                                        self.tracker, display_queue)
            processor.start()
            self.processors.append(processor)

        logger.info(f"FaceWorker 已启动: {len(self.processors)} 路摄像头, "
                    f"显示: {'开' if not self.no_display else '关'}")

    def stop(self):
        self._running = False
        for p in self.processors:
            p.stop()
        if self.display:
            self.display.stop()
        # 清理过期轨迹
        self.tracker.cleanup_old(self.config.TRAJECTORY_MAX_AGE)
        logger.info("FaceWorker 已停止")

    def reload_known_faces(self):
        self.load_guests_from_api()

    def get_stats(self) -> dict:
        return {
            "engine": self.engine.get_stats(),
            "tracker": {
                "total_persons": len(self.tracker.persons),
                "active_persons": len(self.tracker.get_active_persons(max_age=60))
            },
            "cameras": [
                {"id": p.camera["id"], "location": p.camera["location"],
                 "running": p.running, "frames": p.frame_count, "fps": p.fps}
                for p in self.processors
            ]
        }


def main():
    import argparse
    parser = argparse.ArgumentParser(description="AutoHotel 人脸识别 Worker")
    parser.add_argument("--api", default="http://localhost:8000/api", help="后端 API")
    parser.add_argument("--camera", type=int, default=0, help="摄像头索引")
    parser.add_argument("--no-camera", action="store_true", help="不启动摄像头")
    parser.add_argument("--no-display", action="store_true", help="不显示窗口")
    args = parser.parse_args()

    config = WorkerConfig()
    config.BACKEND_URL = args.api
    if args.no_camera:
        config.CAMERAS = []
    else:
        config.CAMERAS = [{"id": "CAM-000", "location": "本地摄像头", "source": args.camera}]

    worker = FaceWorker(config, no_display=args.no_display)

    try:
        worker.start()
        logger.info("FaceWorker 运行中，按 ESC 或 q 关闭窗口...")
        while worker._running:
            time.sleep(1)
            # 清理过期轨迹
            worker.tracker.cleanup_old(config.TRAJECTORY_MAX_AGE)
    except KeyboardInterrupt:
        logger.info("收到停止信号")
    finally:
        worker.stop()


if __name__ == "__main__":
    main()
