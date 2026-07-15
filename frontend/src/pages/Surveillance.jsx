import { useState, useEffect, useRef } from "react";
import {
  Card, Row, Col, Table, Tag, Empty, Badge, Drawer,
  Descriptions, Button, Space, Statistic, Switch, message,
  Timeline, Steps
} from "antd";
import {
  VideoCameraOutlined, UserOutlined, WarningOutlined,
  EyeOutlined, ReloadOutlined, PlayCircleOutlined,
  PauseCircleOutlined, EnvironmentOutlined,
  CloudServerOutlined, CheckCircleOutlined, CloseCircleOutlined,
  AimOutlined, NodeIndexOutlined
} from "@ant-design/icons";
import api, { getCameras, runTrajectoryAnalysis, getCurfewInfo } from "../api";

export default function Surveillance() {
  const [cameras, setCameras] = useState([]);
  const [loading, setLoading] = useState(true);
  const [trajectories, setTrajectories] = useState([]);
  const [strangers, setStrangers] = useState([]);
  const [faceStats, setFaceStats] = useState(null);
  const [workerStatus, setWorkerStatus] = useState(null);
  const [allTrajectories, setAllTrajectories] = useState([]);
  const [selectedPerson, setSelectedPerson] = useState(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [trajDrawerOpen, setTrajDrawerOpen] = useState(false);
  const [selectedTrajectory, setSelectedTrajectory] = useState(null);
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [wsConnected, setWsConnected] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [curfewInfo, setCurfewInfo] = useState(null);
  const wsRef = useRef(null);
  const refreshTimer = useRef(null);

  const loadData = async () => {
    try {
      const [camRes, trajRes, strRes, statsRes, workerRes, allTrajRes] = await Promise.allSettled([
        getCameras(),
        api.get("/surveillance/trajectories?limit=50"),
        api.get("/surveillance/strangers?limit=50"),
        api.get("/face-recognition/stats"),
        api.get("/face-recognition/worker/status"),
        api.get("/face-recognition/trajectories?limit=50"),
      ]);
      if (camRes.status === "fulfilled") setCameras(camRes.value.data || camRes.value);
      if (trajRes.status === "fulfilled") setTrajectories(trajRes.value.data || []);
      if (strRes.status === "fulfilled") setStrangers(strRes.value.data || []);
      if (statsRes.status === "fulfilled") setFaceStats(statsRes.value.data);
      if (workerRes.status === "fulfilled") setWorkerStatus(workerRes.value.data);
      if (allTrajRes.status === "fulfilled") setAllTrajectories(allTrajRes.value.data || []);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
    const connectWs = () => {
      const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
      const wsUrl = `${protocol}//${window.location.hostname}:8000/ws/alerts`;
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;
      ws.onopen = () => setWsConnected(true);
      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          if (data.type === "stranger_detected") {
            message.warning(`Stranger: ${data.data.stranger_label} - ${data.data.camera_location}`);
            loadData();
          }
        } catch (e) {}
      };
      ws.onclose = () => { setWsConnected(false); setTimeout(connectWs, 5000); };
      ws.onerror = () => ws.close();
    };
    connectWs();
    getCurfewInfo().then(res => setCurfewInfo(res.data)).catch(() => {});
    return () => {
      if (wsRef.current) wsRef.current.close();
      if (refreshTimer.current) clearInterval(refreshTimer.current);
    };
  }, []);

  useEffect(() => {
    if (autoRefresh) {
      refreshTimer.current = setInterval(loadData, 10000);
    } else {
      if (refreshTimer.current) clearInterval(refreshTimer.current);
    }
    return () => { if (refreshTimer.current) clearInterval(refreshTimer.current); };
  }, [autoRefresh]);

  const onlineCount = cameras.filter(c => c.status === "online").length;
  const engineStats = faceStats || {};
  const workerOnline = workerStatus?.online || false;
  const trackerStats = workerStatus?.stats?.tracker || {};

  const runAnalysis = async () => {
    setAnalyzing(true);
    try {
      const res = await runTrajectoryAnalysis();
      message.success(res.data?.message || "分析完成");
      loadData();
    } catch (e) {
      message.error("分析失败");
    }
    setAnalyzing(false);
  };

  const getDirectionTag = (dir) => {
    const map = {
      "first_seen": { color: "green", text: "首次出现" },
      "enter": { color: "blue", text: "进入" },
      "lobby": { color: "cyan", text: "大厅" },
      "upstairs": { color: "orange", text: "上楼" },
      "downstairs": { color: "gold", text: "下楼" },
      "move": { color: "purple", text: "移动" },
      "outside": { color: "red", text: "外部" },
    };
    const m = map[dir] || { color: "default", text: dir };
    return <Tag color={m.color}>{m.text}</Tag>;
  };

  return (
    <div>
      {/* 顶部统计栏 */}
      <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
        <Col span={4}>
          <Card size="small">
            <Statistic title="Cameras" value={cameras.length} prefix={<VideoCameraOutlined />} />
          </Card>
        </Col>
        <Col span={4}>
          <Card size="small">
            <Statistic title="Online" value={onlineCount}
              valueStyle={{ color: onlineCount > 0 ? "#3f8600" : "#cf1322" }}
              prefix={<Badge status={onlineCount > 0 ? "success" : "error"} />} />
          </Card>
        </Col>
        <Col span={4}>
          <Card size="small">
            <Statistic title="Known Faces" value={engineStats.known_faces_count || 0}
              prefix={<UserOutlined />} />
          </Card>
        </Col>
        <Col span={4}>
          <Card size="small">
            <Statistic title="Active Persons" value={trackerStats.active_persons || 0}
              prefix={<AimOutlined />} />
          </Card>
        </Col>
        <Col span={4}>
          <Card size="small">
            <Statistic title="Engine" value={engineStats.mode || "N/A"}
              valueStyle={{ color: engineStats.initialized ? "#3f8600" : "#cf1322" }}
              prefix={engineStats.initialized ? <CheckCircleOutlined /> : <CloseCircleOutlined />} />
          </Card>
        </Col>
        <Col span={4}>
          <Card size="small">
            <Statistic title="Worker" value={workerOnline ? "Online" : "Offline"}
              valueStyle={{ color: workerOnline ? "#3f8600" : "#cf1322" }}
              prefix={workerOnline ? <CloudServerOutlined /> : <CloseCircleOutlined />} />
          </Card>
        </Col>
      </Row>

      {/* Worker 详情 */}
      {workerStatus?.stats?.engine && (
        <Card size="small" style={{ marginBottom: 24 }}>
          <Row gutter={16}>
            <Col span={4}><span style={{ color: "#888" }}>Mode: </span><Tag color="blue">{workerStatus.stats.engine.mode}</Tag></Col>
            <Col span={4}><span style={{ color: "#888" }}>Frames: </span><strong>{workerStatus.stats.engine.frame_count || 0}</strong></Col>
            <Col span={4}><span style={{ color: "#888" }}>Detections: </span><strong>{workerStatus.stats.engine.detection_count || 0}</strong></Col>
            <Col span={4}><span style={{ color: "#888" }}>Uptime: </span><strong>{workerStatus.stats.engine.uptime_seconds ? `${Math.floor(workerStatus.stats.engine.uptime_seconds)}s` : "0s"}</strong></Col>
            <Col span={4}><span style={{ color: "#888" }}>Total Tracked: </span><strong>{trackerStats.total_persons || 0}</strong></Col>
            <Col span={4}><span style={{ color: "#888" }}>Heartbeat: </span>
              <Tag color={workerOnline ? "green" : "red"}>
                {workerStatus.last_heartbeat ? new Date(workerStatus.last_heartbeat).toLocaleTimeString("zh-CN") : "N/A"}
              </Tag>
            </Col>
          </Row>
        </Card>
      )}

      {/* 控制栏 */}
      <Card size="small" style={{ marginBottom: 24 }}
        extra={
          <Space>
            <Tag color={wsConnected ? "success" : "error"}>{wsConnected ? "Live" : "Disconnected"}</Tag>
            <Switch checkedChildren={<PlayCircleOutlined />} unCheckedChildren={<PauseCircleOutlined />}
              checked={autoRefresh} onChange={setAutoRefresh} />
            <Button icon={<ReloadOutlined />} onClick={loadData} size="small">Refresh</Button>
          </Space>
        }>
        <Space>
          <VideoCameraOutlined style={{ fontSize: 20 }} />
          <span style={{ fontSize: 16, fontWeight: 600 }}>Surveillance Monitor</span>
          {engineStats.initialized && <Tag color="green">Face Engine Active</Tag>}
        </Space>
      </Card>

      {/* 摄像头网格 */}
      {/* 轨迹分析控制 */}
      <Card size="small" style={{ marginBottom: 16 }}>
        <Row gutter={16} align="middle">
          <Col>
            <Button icon={<ReloadOutlined />} onClick={runAnalysis} loading={analyzing} type="primary" ghost>
              运行轨迹分析
            </Button>
          </Col>
          <Col>
            {curfewInfo && (
              <Tag color={curfewInfo.is_curfew ? "red" : "green"}>
                {curfewInfo.is_curfew ? "宵禁中" : "非宵禁时段"}
                {" "}({curfewInfo.curfew_start}:00-{curfewInfo.curfew_end}:00)
              </Tag>
            )}
          </Col>
          <Col>
            <Tag color="blue">敏感区域: {curfewInfo?.sensitive_zones?.join(", ") || "3-5楼走廊"}</Tag>
          </Col>
          <Col>
            <Tag color="cyan">公共区域: {curfewInfo?.public_zones?.join(", ") || "大厅, 酒店外"}</Tag>
          </Col>
        </Row>
      </Card>
      
      <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
        {cameras.map(cam => (
          <Col key={cam.id} xs={24} sm={12} md={8} lg={6}>
            <Card size="small" title={<Space><VideoCameraOutlined />{cam.location}</Space>}
              extra={<Tag color={cam.status === "online" ? "green" : "red"}>{cam.status === "online" ? "Online" : "Offline"}</Tag>}>
              <div style={{ height: 160, background: "#0d1117", borderRadius: 8,
                display: "flex", alignItems: "center", justifyContent: "center", position: "relative", overflow: "hidden" }}>
                {cam.status === "online" ? (
                  <div style={{ textAlign: "center", color: "#58a6ff" }}>
                    <VideoCameraOutlined style={{ fontSize: 32, marginBottom: 8 }} />
                    <div style={{ fontSize: 12 }}>Stream Active</div>
                  </div>
                ) : (
                  <Empty description="Waiting" image={Empty.PRESENTED_IMAGE_SIMPLE} imageStyle={{ height: 40 }} />
                )}
                <div style={{ position: "absolute", top: 8, right: 8, fontSize: 10, color: "#58a6ff" }}>{cam.id}</div>
              </div>
            </Card>
          </Col>
        ))}
      </Row>

      {/* 人员轨迹 */}
      <Card title={<><NodeIndexOutlined /> Person Trajectories</>} size="small" style={{ marginBottom: 16 }}>
        <Table
          dataSource={allTrajectories.slice(0, 15)}
          rowKey="person_id" pagination={false} size="small"
          columns={[
            { title: "ID", dataIndex: "person_id", width: 90, render: v => <Tag>{v}</Tag> },
            { title: "Name", dataIndex: "guest_name", width: 100, render: v => v ? <Tag color="green">{v}</Tag> : <Tag color="volcano">{""}</Tag> },
            { title: "Stranger", dataIndex: "stranger_label", width: 90, render: v => v ? <Tag color="red">{v}</Tag> : "-" },
            { title: "Appearances", dataIndex: "appearances", width: 80 },
            { title: "First Seen", dataIndex: "first_seen", width: 160, render: v => v ? new Date(v).toLocaleTimeString("zh-CN") : "-" },
            { title: "Last Seen", dataIndex: "last_seen", width: 160, render: v => v ? new Date(v).toLocaleTimeString("zh-CN") : "-" },
            { title: "Trajectory", dataIndex: "trajectory", width: 300,
              render: (traj) => (
                <Space wrap size={[0, 2]}>
                  {traj?.slice(0, 6).map((t, i) => (
                    <span key={i}>
                      {getDirectionTag(t.direction)}
                      <span style={{ fontSize: 10, color: "#888" }}>{t.location}</span>
                      {i < Math.min(traj.length, 6) - 1 && <span style={{ color: "#888" }}> → </span>}
                    </span>
                  ))}
                  {traj?.length > 6 && <Tag>+{traj.length - 6} more</Tag>}
                </Space>
              )
            },
            { title: "", width: 40, render: (_, record) => (
              <Button type="link" size="small" icon={<EyeOutlined />}
                onClick={() => { setSelectedTrajectory(record); setTrajDrawerOpen(true); }} />
            )}
          ]}
          locale={{ emptyText: "No trajectory data (start FaceWorker)" }}
        />
      </Card>

      {/* 陌生人 */}
      <Card title={<><WarningOutlined /> Strangers</>} size="small" style={{ marginBottom: 16 }}>
        <Table
          dataSource={strangers.slice(0, 10)}
          rowKey="id" pagination={false} size="small"
          columns={[
            { title: "Label", dataIndex: "stranger_label", width: 90, render: v => <Tag color="volcano">{v}</Tag> },
            { title: "Location", dataIndex: "camera_location", width: 100 },
            { title: "Time", dataIndex: "first_seen", width: 140, render: v => v ? new Date(v).toLocaleTimeString("zh-CN") : "-" },
            { title: "Status", dataIndex: "is_handled", width: 70, render: v => v ? <Tag color="green">Handled</Tag> : <Tag color="red">Pending</Tag> }
          ]}
          locale={{ emptyText: "No stranger records" }}
        />
      </Card>

      {/* 轨迹详情抽屉 */}
      <Drawer title="Trajectory Detail" open={trajDrawerOpen} onClose={() => setTrajDrawerOpen(false)} width={500}>
        {selectedTrajectory && (
          <>
            <Descriptions column={2} size="small" bordered style={{ marginBottom: 16 }}>
              <Descriptions.Item label="Person ID">{selectedTrajectory.person_id}</Descriptions.Item>
              <Descriptions.Item label="Name">{selectedTrajectory.guest_name || selectedTrajectory.stranger_label || "Unknown"}</Descriptions.Item>
              <Descriptions.Item label="Guest ID">{selectedTrajectory.guest_id || "-"}</Descriptions.Item>
              <Descriptions.Item label="Appearances">{selectedTrajectory.appearances}</Descriptions.Item>
              <Descriptions.Item label="First Seen">{selectedTrajectory.first_seen ? new Date(selectedTrajectory.first_seen).toLocaleString("zh-CN") : "-"}</Descriptions.Item>
              <Descriptions.Item label="Last Seen">{selectedTrajectory.last_seen ? new Date(selectedTrajectory.last_seen).toLocaleString("zh-CN") : "-"}</Descriptions.Item>
            </Descriptions>
            <h4>Movement Timeline</h4>
            <Timeline
              items={(selectedTrajectory.trajectory || []).map((t, i) => ({
                color: t.guest_id ? "green" : "red",
                children: (
                  <div>
                    <div style={{ fontWeight: 500 }}>{t.location}</div>
                    <div style={{ fontSize: 12, color: "#888" }}>
                      {t.timestamp ? new Date(t.timestamp).toLocaleTimeString("zh-CN") : ""} — {getDirectionTag(t.direction)}
                    </div>
                  </div>
                )
              }))}
            />
          </>
        )}
      </Drawer>
    </div>
  );
}
