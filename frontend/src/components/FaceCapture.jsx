import { useState, useRef, useCallback, useEffect } from "react";
import { Button, message, Spin, Tag, Select } from "antd";
import { CameraOutlined, ReloadOutlined, CheckCircleOutlined, CloseCircleOutlined } from "@ant-design/icons";
import api from "../api";

export default function FaceCapture({ guestIdCard, onFaceCaptured, onFaceMatched }) {
  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const streamRef = useRef(null);
  const [cameraReady, setCameraReady] = useState(false);
  const [captured, setCaptured] = useState(false);
  const [capturedImage, setCapturedImage] = useState(null);
  const [matching, setMatching] = useState(false);
  const [matchResult, setMatchResult] = useState(null);
  const [error, setError] = useState("");
  const [cameras, setCameras] = useState([]);
  const [selectedCamera, setSelectedCamera] = useState(null);

  // Enumerate cameras
  useEffect(() => {
    navigator.mediaDevices.enumerateDevices().then((devices) => {
      const videoDevices = devices
        .filter((d) => d.kind === "videoinput")
        .map((d, i) => ({ value: d.deviceId, label: d.label || `摄像头 ${i + 1}` }));
      setCameras(videoDevices);
      if (videoDevices.length > 0 && !selectedCamera) {
        setSelectedCamera(videoDevices[0].value);
      }
    }).catch(() => {});
  }, []);

  const startCamera = useCallback(async () => {
    setError("");
    setMatchResult(null);
    setCaptured(false);
    setCapturedImage(null);
    try {
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
      }
      const constraints = {
        video: {
          width: 640, height: 480, facingMode: "user",
          ...(selectedCamera ? { deviceId: { exact: selectedCamera } } : {}),
        },
      };
      const stream = await navigator.mediaDevices.getUserMedia(constraints);
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
      }
      setCameraReady(true);
    } catch (e) {
      setError("无法访问摄像头，请检查权限");
      setCameraReady(false);
    }
  }, [selectedCamera]);

  useEffect(() => {
    startCamera();
    return () => {
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
      }
    };
  }, [startCamera]);

  const capture = () => {
    if (!videoRef.current || !canvasRef.current) return;
    const video = videoRef.current;
    const canvas = canvasRef.current;
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext("2d");
    ctx.drawImage(video, 0, 0);
    const base64 = canvas.toDataURL("image/jpeg", 0.85).split(",")[1];
    setCapturedImage(base64);
    setCaptured(true);
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      setCameraReady(false);
    }
  };

  const retake = () => {
    setCaptured(false);
    setCapturedImage(null);
    setMatchResult(null);
    startCamera();
  };

  const doMatch = async () => {
    if (!capturedImage) return;
    setMatching(true);
    try {
      const res = await api.post("/face-recognition/match", {
        image_base64: capturedImage,
      });
      const data = res.data;
      setMatchResult(data);
      if (data.is_match && onFaceMatched) {
        onFaceMatched(data);
      }
      if (onFaceCaptured) {
        onFaceCaptured({ face_image_base64: capturedImage, ...data });
      }
    } catch (e) {
      setError("人脸匹配请求失败");
      if (onFaceCaptured) {
        onFaceCaptured({ face_image_base64: capturedImage, is_match: false });
      }
    }
    setMatching(false);
  };

  return (
    <div style={{ textAlign: "center" }}>
      {cameras.length > 1 && (
        <div style={{ marginBottom: 8 }}>
          <Select
            size="small"
            value={selectedCamera}
            onChange={(v) => { setSelectedCamera(v); setCameraReady(false); }}
            options={cameras}
            style={{ width: 200 }}
            placeholder="选择摄像头"
          />
        </div>
      )}
      <div
        style={{
          width: 320,
          height: 240,
          margin: "0 auto 12px",
          background: "#1a1a2e",
          borderRadius: 8,
          overflow: "hidden",
          position: "relative",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        {!captured && (
          <video
            ref={videoRef}
            autoPlay
            playsInline
            muted
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        )}
        {captured && capturedImage && (
          <img
            src={`data:image/jpeg;base64,${capturedImage}`}
            alt="Captured"
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        )}
        {!cameraReady && !captured && (
          <div style={{ color: "#888" }}>
            <CameraOutlined style={{ fontSize: 32 }} />
            <div style={{ fontSize: 12, marginTop: 8 }}>摄像头未就绪</div>
          </div>
        )}
        <canvas ref={canvasRef} style={{ display: "none" }} />
      </div>

      {error && (
        <div style={{ color: "#ff4d4f", marginBottom: 8, fontSize: 12 }}>{error}</div>
      )}

      {matchResult && (
        <div style={{ marginBottom: 12 }}>
          {matchResult.is_match ? (
            <Tag color="green" icon={<CheckCircleOutlined />}>
              已匹配: {matchResult.guest_name} (相似度: {(matchResult.similarity * 100).toFixed(0)}%)
            </Tag>
          ) : (
            <Tag color="orange" icon={<CloseCircleOutlined />}>
              新面孔，将自动注册
            </Tag>
          )}
        </div>
      )}

      <div style={{ display: "flex", gap: 8, justifyContent: "center" }}>
        {!captured ? (
          <Button
            type="primary"
            icon={<CameraOutlined />}
            onClick={capture}
            disabled={!cameraReady}
          >
            拍照采集
          </Button>
        ) : (
          <>
            <Button icon={<ReloadOutlined />} onClick={retake}>
              重拍
            </Button>
            <Button
              type="primary"
              icon={<CheckCircleOutlined />}
              onClick={doMatch}
              loading={matching}
            >
              确认录入
            </Button>
          </>
        )}
      </div>
    </div>
  );
}
