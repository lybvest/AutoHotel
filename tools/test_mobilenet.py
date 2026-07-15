"""测试 torchvision MobileNetV3 特征提取"""
import torch
import torchvision.transforms as T
import torchvision.models as models
import numpy as np
import cv2

# 加载预训练的 MobileNetV3 Small（已经缓存在本地）
print("Loading MobileNetV3 Small...")
model = models.mobilenet_v3_small(weights="DEFAULT")
model.eval()

# 去掉分类头，用于特征提取
feature_extractor = torch.nn.Sequential(*list(model.children())[:-1])
print(f"Feature dim: {model.classifier[0].in_features}")  # 576

# 测试一张随机"人脸"图像
img = np.zeros((224, 224, 3), dtype=np.uint8)
cv2.circle(img, (112, 112), 80, (200, 200, 200), -1)

# 预处理
transform = T.Compose([
    T.ToTensor(),
    T.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
])
tensor = transform(img).unsqueeze(0)

with torch.no_grad():
    features = feature_extractor(tensor)
    features = features.flatten()
    print(f"Feature shape: {features.shape}")
    # 降维到128维
    if features.shape[0] > 128:
        # 使用平均池化降维
        features_128 = features.reshape(-1, 128).mean(dim=0)
        print(f"Reduced to 128-dim: {features_128.shape}")
        # 归一化
        features_128 = features_128 / features_128.norm()
        print(f"Normalized, norm={features_128.norm():.4f}")

print("MobileNetV3 feature extraction OK!")
