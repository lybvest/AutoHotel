import requests
import os

save_dir = "E:/codeX/AutoHotel/backend/data/models"
os.makedirs(save_dir, exist_ok=True)

# Try downloading insightface buffalo_l model from various sources
# buffalo_l includes: detection (scrfd_10g), recognition (w600k_r50), gender/age
files = [
    # From HF Mirror
    ("https://hf-mirror.com/deepinsight/insightface/resolve/main/models/buffalo_l/1k3d68.onnx", "1k3d68.onnx"),
    ("https://hf-mirror.com/deepinsight/insightface/resolve/main/models/buffalo_l/2d106det.onnx", "2d106det.onnx"),
    ("https://hf-mirror.com/deepinsight/insightface/resolve/main/models/buffalo_l/det_10g.onnx", "det_10g.onnx"),
    ("https://hf-mirror.com/deepinsight/insightface/resolve/main/models/buffalo_l/genderage.onnx", "genderage.onnx"),
    ("https://hf-mirror.com/deepinsight/insightface/resolve/main/models/buffalo_l/w600k_r50.onnx", "w600k_r50.onnx"),
]

for url, fname in files:
    try:
        print(f"Downloading {fname}...")
        resp = requests.get(url, timeout=60, stream=True)
        if resp.status_code == 200:
            fpath = os.path.join(save_dir, fname)
            total = int(resp.headers.get("content-length", 0))
            with open(fpath, "wb") as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    f.write(chunk)
            size_mb = os.path.getsize(fpath) / (1024*1024)
            print(f"  OK: {fname} ({size_mb:.1f} MB)")
        else:
            print(f"  Failed: HTTP {resp.status_code}")
    except Exception as e:
        print(f"  Error: {e}")

print("Done")
