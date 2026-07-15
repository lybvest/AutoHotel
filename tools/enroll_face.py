"""
人脸采集工具 (YOLO + MobileNetV3 版)
运行环境: obb_tracking conda

用法:
  python enroll_face.py --guest-id <id> --name <姓名> [--image <图片路径>] [--camera <摄像头索引>]
"""
import os
import sys
import json
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

import cv2
import numpy as np
import requests

from app.services.face_recognition.engine import FaceRecognitionEngine, FaceEngineConfig

API_BASE = os.environ.get("AUTOHOTEL_API", "http://localhost:8000/api")


def enroll_from_image(image_path: str, guest_id: str, name: str):
    print(f"从图片采集人脸: {image_path}")
    img = cv2.imread(image_path)
    if img is None:
        print(f"错误: 无法读取图片 {image_path}")
        return False

    engine = FaceRecognitionEngine()
    engine.initialize()

    # 先用 YOLO 检测人脸
    faces = engine.detect_faces(img)
    if not faces:
        print("未检测到人脸，尝试直接提取特征...")
        embedding = engine._extract_embedding_from_image(img)
    else:
        print(f"检测到 {len(faces)} 张人脸，使用第一张")
        face = faces[0]
        embedding = engine.extract_embedding(img, face)

    if embedding is None:
        print("特征提取失败")
        return False

    print(f"特征提取成功，维度: {len(embedding)}")

    # 保存快照
    snapshot = engine.save_snapshot(img, faces[0] if faces else None, f"enroll_{guest_id}")
    print(f"快照: {snapshot}")

    # 推送到后端
    payload = {
        "guest_id": guest_id,
        "face_encoding": embedding.tolist(),
        "face_image_path": snapshot
    }

    try:
        resp = requests.post(f"{API_BASE}/face-recognition/register", json=payload, timeout=10)
        if resp.status_code == 200:
            print(f"人脸注册成功: {name} ({guest_id})")
            return True
        else:
            print(f"注册失败: {resp.status_code} - {resp.text}")
            return False
    except Exception as e:
        print(f"API请求失败: {e}")
        return False


def enroll_from_camera(camera_idx: int, guest_id: str, name: str):
    print(f"从摄像头采集人脸 (索引: {camera_idx})")
    print("按空格键拍照，按 ESC 退出")

    cap = cv2.VideoCapture(camera_idx, cv2.CAP_DSHOW)
    if not cap.isOpened():
        print(f"错误: 无法打开摄像头 {camera_idx}")
        return False

    engine = FaceRecognitionEngine()
    engine.initialize()

    frame_count = 0
    detected_faces = []

    while True:
        ret, frame = cap.read()
        if not ret:
            continue

        display = frame.copy()
        frame_count += 1

        if frame_count % 5 == 0:
            detected_faces = engine.detect_faces(frame)

        for face in detected_faces:
            x, y, w, h = face.bbox
            cv2.rectangle(display, (x, y), (x + w, y + h), (0, 255, 0), 2)
            cv2.putText(display, f"Face {face.confidence:.2f}", (x, y - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)

        cv2.putText(display, "SPACE: Capture | ESC: Quit", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        cv2.imshow("Face Enrollment (YOLO+MobileNet)", display)

        key = cv2.waitKey(1) & 0xFF
        if key == 27:
            break
        elif key == 32:
            if detected_faces:
                face = detected_faces[0]
                embedding = engine.extract_embedding(frame, face)
                if embedding is not None:
                    snapshot = engine.save_snapshot(frame, face, f"enroll_{guest_id}")
                    payload = {
                        "guest_id": guest_id,
                        "face_encoding": embedding.tolist(),
                        "face_image_path": snapshot
                    }
                    try:
                        resp = requests.post(f"{API_BASE}/face-recognition/register", json=payload, timeout=10)
                        if resp.status_code == 200:
                            print(f"人脸注册成功: {name}")
                            cv2.putText(display, "SUCCESS!", (200, 200),
                                        cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 255, 0), 3)
                            cv2.imshow("Face Enrollment (YOLO+MobileNet)", display)
                            cv2.waitKey(1000)
                            break
                    except Exception as e:
                        print(f"注册失败: {e}")
            else:
                print("未检测到人脸，请对准摄像头")

    cap.release()
    cv2.destroyAllWindows()
    return True


def main():
    parser = argparse.ArgumentParser(description="AutoHotel 人脸采集工具")
    parser.add_argument("--guest-id", required=True, help="客人ID")
    parser.add_argument("--name", required=True, help="客人姓名")
    parser.add_argument("--image", help="图片路径")
    parser.add_argument("--camera", type=int, default=0, help="摄像头索引")
    parser.add_argument("--api", default="http://localhost:8000/api", help="后端API地址")
    args = parser.parse_args()

    global API_BASE
    API_BASE = args.api

    if args.image:
        success = enroll_from_image(args.image, args.guest_id, args.name)
    else:
        success = enroll_from_camera(args.camera, args.guest_id, args.name)

    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
