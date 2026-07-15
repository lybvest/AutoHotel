import { useState, useRef, useEffect, useCallback } from "react";
import { Card, Button, Input, message, Result, Steps, Descriptions, Tag, Spin, Select } from "antd";
import {
  IdcardOutlined, CameraOutlined, CheckCircleOutlined,
  HomeOutlined, KeyOutlined, ReloadOutlined, UserOutlined
} from "@ant-design/icons";
import api, { getGuestByIdCard, createBooking, checkIn } from "../api";
import dayjs from "dayjs";

export default function SelfCheckIn() {
  const [step, setStep] = useState(0);
  const [idCard, setIdCard] = useState("");
  const [loading, setLoading] = useState(false);
  const [guestData, setGuestData] = useState(null);
  const [faceData, setFaceData] = useState(null);
  const [faceMatched, setFaceMatched] = useState(false);
  const [selectedRoom, setSelectedRoom] = useState(null);
  const [checkInResult, setCheckInResult] = useState(null);
  const [error, setError] = useState("");

  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const streamRef = useRef(null);
  const [cameraReady, setCameraReady] = useState(false);
  const [capturedImage, setCapturedImage] = useState(null);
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

  const handleIdCard = async () => {
    if (idCard.length !== 18) {
      message.warning("请输入18位身份证号");
      return;
    }
    setLoading(true);
    setError("");
    try {
      const res = await getGuestByIdCard(idCard);
      setGuestData(res.data);
      if (res.data.is_blacklisted) {
        setError(`客人 ${res.data.name} 在黑名单中: ${res.data.blacklist_reason}`);
        setLoading(false);
        return;
      }
      setStep(1);
    } catch (e) {
      setGuestData(null);
      setStep(1);
    }
    setLoading(false);
  };

  const startCamera = useCallback(async () => {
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
      if (videoRef.current) videoRef.current.srcObject = stream;
      setCameraReady(true);
    } catch (e) {
      setError("无法访问摄像头");
    }
  }, [selectedCamera]);

  useEffect(() => {
    if (step === 1) startCamera();
    return () => {
      if (streamRef.current) streamRef.current.getTracks().forEach((t) => t.stop());
    };
  }, [step, startCamera]);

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
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      setCameraReady(false);
    }
  };

  const verifyFace = async () => {
    if (!capturedImage) return;
    setLoading(true);
    try {
      const res = await api.post("/face-recognition/match", {
        image_base64: capturedImage,
      });
      const data = res.data;
      setFaceData(data);
      if (data.is_match) {
        setFaceMatched(true);
        message.success(`人脸验证通过: ${data.guest_name}`);
      } else {
        setFaceData({ ...data, face_image_base64: capturedImage });
        message.info("新面孔，将自动注册");
      }
      setStep(2);
    } catch (e) {
      setFaceData({ face_image_base64: capturedImage, is_match: false });
      setStep(2);
    }
    setLoading(false);
  };

  const autoAssign = async () => {
    setLoading(true);
    try {
      const rec = await api.get("/smart/recommend-rooms");
      const rooms = rec.data || [];
      if (rooms.length === 0) {
        setError("暂无可用房间");
        setLoading(false);
        return;
      }
      const best = rooms[0];
      setSelectedRoom(best);
      setStep(3);
    } catch (e) {
      setError("获取房间失败");
    }
    setLoading(false);
  };

  const confirmCheckIn = async () => {
    if (!selectedRoom) return;
    setLoading(true);
    try {
      const now = dayjs();
      const booking = await createBooking({
        guest_name: guestData?.name || "自助入住客人",
        guest_id_card: idCard,
        guest_phone: guestData?.phone || "",
        guest_gender: guestData?.gender || "unknown",
        room_id: selectedRoom.room_id,
        source: "walk_in",
        expected_check_in: now.toISOString(),
        expected_check_out: now.add(1, "day").toISOString(),
        deposit: 0,
        room_price: selectedRoom.base_price || 0,
        remark: "自助入住",
        face_encoding: faceData?.face_encoding || null,
        face_image_base64: faceData?.face_image_base64 || null,
      });
      const result = await checkIn(booking.data.id, { payment_method: "cash" });
      setCheckInResult({
        room_number: selectedRoom.room_number,
        password: result.data?.data?.password || "请查看短信",
        message: result.data?.message || "入住成功",
      });
      setStep(4);
    } catch (e) {
      setError(e.response?.data?.detail || "入住失败，请重试");
    }
    setLoading(false);
  };

  const reset = () => {
    setStep(0);
    setIdCard("");
    setGuestData(null);
    setFaceData(null);
    setFaceMatched(false);
    setSelectedRoom(null);
    setCheckInResult(null);
    setCapturedImage(null);
    setError("");
  };

  return (
    <div style={{ maxWidth: 500, margin: "40px auto" }}>
      <Card
        title={
          <div style={{ textAlign: "center", fontSize: 20 }}>
            <HomeOutlined /> 自助入住终端
          </div>
        }
      >
        <Steps
          current={step}
          size="small"
          style={{ marginBottom: 24 }}
          items={[
            { title: "身份证", icon: <IdcardOutlined /> },
            { title: "人脸", icon: <CameraOutlined /> },
            { title: "选房", icon: <HomeOutlined /> },
            { title: "入住", icon: <KeyOutlined /> },
          ]}
        />

        {step === 0 && (
          <div style={{ textAlign: "center" }}>
            <IdcardOutlined style={{ fontSize: 48, color: "#1890ff", marginBottom: 16 }} />
            <div style={{ marginBottom: 16, color: "#666" }}>
              请将身份证放在读卡器上，或手动输入身份证号
            </div>
            <Input
              size="large"
              placeholder="输入身份证号"
              value={idCard}
              onChange={(e) => setIdCard(e.target.value)}
              onPressEnter={handleIdCard}
              maxLength={18}
              style={{ marginBottom: 12 }}
            />
            <Button type="primary" size="large" onClick={handleIdCard} loading={loading} block>
              确认身份
            </Button>
            {error && <div style={{ color: "#ff4d4f", marginTop: 12 }}>{error}</div>}
          </div>
        )}

        {step === 1 && (
          <div style={{ textAlign: "center" }}>
            {guestData && (
              <Descriptions size="small" column={2} bordered style={{ marginBottom: 16 }}>
                <Descriptions.Item label="姓名">{guestData.name}</Descriptions.Item>
                <Descriptions.Item label="身份证">{guestData.id_card_number}</Descriptions.Item>
              </Descriptions>
            )}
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
                width: 320, height: 240, margin: "0 auto 12px",
                background: "#1a1a2e", borderRadius: 8, overflow: "hidden",
                display: "flex", alignItems: "center", justifyContent: "center",
              }}
            >
              {!capturedImage ? (
                <video ref={videoRef} autoPlay playsInline muted
                  style={{ width: "100%", height: "100%", objectFit: "cover" }} />
              ) : (
                <img src={`data:image/jpeg;base64,${capturedImage}`}
                  alt="Captured" style={{ width: "100%", height: "100%", objectFit: "cover" }} />
              )}
              {!cameraReady && !capturedImage && (
                <div style={{ color: "#888" }}>
                  <CameraOutlined style={{ fontSize: 32 }} />
                  <div style={{ fontSize: 12 }}>摄像头未就绪</div>
                </div>
              )}
              <canvas ref={canvasRef} style={{ display: "none" }} />
            </div>
            {!capturedImage ? (
              <Button type="primary" icon={<CameraOutlined />} onClick={capture}
                disabled={!cameraReady} size="large">
                拍照
              </Button>
            ) : (
              <div style={{ display: "flex", gap: 8, justifyContent: "center" }}>
                <Button icon={<ReloadOutlined />} onClick={() => { setCapturedImage(null); startCamera(); }}>
                  重拍
                </Button>
                <Button type="primary" icon={<CheckCircleOutlined />}
                  onClick={verifyFace} loading={loading} size="large">
                  验证人脸
                </Button>
              </div>
            )}
            {error && <div style={{ color: "#ff4d4f", marginTop: 12 }}>{error}</div>}
          </div>
        )}

        {step === 2 && (
          <div style={{ textAlign: "center" }}>
            {faceMatched ? (
              <Result status="success" title="人脸验证通过"
                subTitle={faceData?.guest_name || "身份已确认"} />
            ) : (
              <Result status="info" title="新客人" subTitle="将自动创建档案并注册人脸" />
            )}
            <Button type="primary" size="large" onClick={autoAssign} loading={loading}>
              自动分配房间
            </Button>
          </div>
        )}

        {step === 3 && selectedRoom && (
          <div style={{ textAlign: "center" }}>
            <CheckCircleOutlined style={{ fontSize: 48, color: "#52c41a", marginBottom: 16 }} />
            <Card size="small" style={{ marginBottom: 16, background: "#f6ffed" }}>
              <Descriptions column={1} size="small" bordered>
                <Descriptions.Item label="房间号">
                  <strong style={{ fontSize: 24 }}>{selectedRoom.room_number}</strong>
                </Descriptions.Item>
                <Descriptions.Item label="房型">{selectedRoom.room_type_name}</Descriptions.Item>
                <Descriptions.Item label="楼层">{selectedRoom.floor}楼</Descriptions.Item>
                <Descriptions.Item label="房价">¥{selectedRoom.base_price}/晚</Descriptions.Item>
              </Descriptions>
            </Card>
            <Button type="primary" size="large" onClick={confirmCheckIn} loading={loading} block>
              确认入住
            </Button>
            {error && <div style={{ color: "#ff4d4f", marginTop: 12 }}>{error}</div>}
          </div>
        )}

        {step === 4 && checkInResult && (
          <div style={{ textAlign: "center" }}>
            <Result
              status="success"
              title="入住成功！"
              subTitle="请记下您的房间号和门锁密码"
              extra={
                <Card size="small" style={{ background: "#f6ffed" }}>
                  <Descriptions column={1} size="small" bordered>
                    <Descriptions.Item label="房间号">
                      <strong style={{ fontSize: 28, color: "#1890ff" }}>
                        {checkInResult.room_number}
                      </strong>
                    </Descriptions.Item>
                    <Descriptions.Item label="门锁密码">
                      <Tag color="green" style={{ fontSize: 18, padding: "4px 12px" }}>
                        <KeyOutlined /> {checkInResult.password}
                      </Tag>
                    </Descriptions.Item>
                  </Descriptions>
                </Card>
              }
            />
            <Button type="primary" size="large" onClick={reset} icon={<ReloadOutlined />}>
              下一位客人
            </Button>
          </div>
        )}

        {loading && <Spin style={{ display: "block", margin: "20px auto" }} />}
      </Card>
    </div>
  );
}
