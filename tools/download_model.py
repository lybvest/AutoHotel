import requests
import os

save_dir = "E:/codeX/AutoHotel/backend/data/models"
os.makedirs(save_dir, exist_ok=True)

# Try to download face embedding models from hf-mirror
# ArcFace / FaceNet ONNX models
urls = [
    # ArcFace ONNX model (w600k_r50, 128-dim embedding)
    "https://hf-mirror.com/deepinsight/insightface/resolve/main/models/buffalo_l/w600k_r50.onnx",
    # Alternative paths
    "https://hf-mirror.com/onnx-community/insightface-w600k_r50/resolve/main/onnx/model.onnx",
    # FaceNet ONNX model
    "https://hf-mirror.com/onnx-community/facenet/resolve/main/onnx/model.onnx",
]

for url in urls:
    try:
        fname_base = url.split("/")[-2] if "/resolve/" in url else url.split("/")[-1]
        print(f"Trying: {url}")
        resp = requests.head(url, timeout=15, allow_redirects=True)
        print(f"  Status: {resp.status_code}, Size: {resp.headers.get('content-length', '?')}")
        if resp.status_code == 200:
            fname = os.path.join(save_dir, f"face_embedding_{fname_base}.onnx")
            resp = requests.get(url, timeout=120, stream=True)
            with open(fname, "wb") as f:
                for chunk in resp.iter_content(8192):
                    f.write(chunk)
            size_mb = os.path.getsize(fname) / (1024*1024)
            print(f"  Downloaded: {size_mb:.1f} MB -> {fname}")
            break
    except Exception as e:
        print(f"  Error: {e}")

# Also try to download detection model from insightface
det_urls = [
    "https://hf-mirror.com/deepinsight/insightface/resolve/main/models/buffalo_l/det_10g.onnx",
]

for url in det_urls:
    try:
        print(f"Trying: {url}")
        resp = requests.head(url, timeout=15, allow_redirects=True)
        print(f"  Status: {resp.status_code}, Size: {resp.headers.get('content-length', '?')}")
        if resp.status_code == 200:
            fname = os.path.join(save_dir, "scrfd_face_detector.onnx")
            resp = requests.get(url, timeout=120, stream=True)
            with open(fname, "wb") as f:
                for chunk in resp.iter_content(8192):
                    f.write(chunk)
            size_mb = os.path.getsize(fname) / (1024*1024)
            print(f"  Downloaded: {size_mb:.1f} MB -> {fname}")
            break
    except Exception as e:
        print(f"  Error: {e}")

print("Done")
