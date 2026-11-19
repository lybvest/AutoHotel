import { useState, useEffect, useRef, useCallback } from "react";
import { Row, Col, Select, Spin, Modal, Form, Input, InputNumber, Button, message, Tabs, Popconfirm, DatePicker, Tooltip, Radio } from "antd";
import { EnvironmentOutlined, DeleteOutlined, EditOutlined, PlusOutlined, ReloadOutlined, ClockCircleOutlined, BookOutlined, UserOutlined, IdcardOutlined, PhoneOutlined } from "@ant-design/icons";
import { getRooms, getRoomTypes, updateRoom, createRoom, deleteRoom, createBooking, getBookings } from "../api";
import dayjs from "dayjs";

const statusColors = { available: "#3d8361", occupied: "#c4554d", dirty: "#d99a3d", maintenance: "#9aa3a0", reserved: "#4a7ba6" };
const statusLabels = { available: "空闲", occupied: "已入住", dirty: "脏房", maintenance: "维修", reserved: "已预订" };

export default function RoomManagement() {
  const [rooms, setRooms] = useState([]);
  const [roomTypes, setRoomTypes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [floorFilter, setFloorFilter] = useState(null);
  const [statusFilter, setStatusFilter] = useState(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingRoom, setEditingRoom] = useState(null);
  const [form] = Form.useForm();
  const [activeTab, setActiveTab] = useState("3");
  const [lastRefresh, setLastRefresh] = useState(null);
  const timerRef = useRef(null);

  // 快速预定
  const [bookingModalOpen, setBookingModalOpen] = useState(false);
  const [bookingRoom, setBookingRoom] = useState(null);
  const [bookingForm] = Form.useForm();
  const [bookingLoading, setBookingLoading] = useState(false);

  const loadRooms = useCallback(async (silent = false) => {
    if (!silent) setLoading(true);
    try {
      const params = {};
      if (floorFilter) params.floor = floorFilter;
      if (statusFilter) params.status = statusFilter;
      const res = await getRooms(params);
      setRooms(res.data);
      setLastRefresh(new Date());
    } catch (e) { console.error(e); }
    if (!silent) setLoading(false);
  }, [floorFilter, statusFilter]);

  useEffect(() => {
    loadRooms();
    timerRef.current = setInterval(() => loadRooms(true), 30000);
    return () => { if (timerRef.current) clearInterval(timerRef.current); };
  }, [loadRooms]);

  useEffect(() => { getRoomTypes().then(r => setRoomTypes(r.data)).catch(() => {}); }, []);

  const handleRoomClick = (room) => {
    setActiveTab(String(room.floor));
    setEditingRoom(room);
    form.setFieldsValue({
      room_number: room.room_number,
      floor: room.floor,
      room_type_id: room.room_type_id,
      status: room.status,
      features: room.features,
      status_since: room.status_since ? dayjs(room.status_since) : null,
      status_until: room.status_until ? dayjs(room.status_until) : null,
      status_change_reason: "",
    });
    setModalOpen(true);
  };

  const handleSave = async () => {
    const values = await form.validateFields();
    const payload = { ...values };
    if (payload.status_since) payload.status_since = payload.status_since.format("YYYY-MM-DDTHH:mm:ss");
    if (payload.status_until) payload.status_until = payload.status_until.format("YYYY-MM-DDTHH:mm:ss");
    try {
      if (editingRoom) {
        await updateRoom(editingRoom.id, payload);
        message.success("房间更新成功");
      } else {
        delete payload.status;
        delete payload.status_since;
        delete payload.status_until;
        delete payload.status_change_reason;
        await createRoom(payload);
        message.success("房间创建成功");
      }
      setModalOpen(false);
      if (values.floor) setActiveTab(String(values.floor));
      loadRooms();
    } catch (e) { const msg = e.response?.data?.detail || "操作失败"; message.error(msg); }
  };

  const handleDelete = async (room) => {
    try {
      await deleteRoom(room.id);
      message.success(`房间 ${room.room_number} 已删除`);
      loadRooms();
    } catch (e) {
      message.error(e.response?.data?.detail || "删除失败");
    }
  };

  // 快速预定
  const handleQuickBook = (room, e) => {
    e.stopPropagation();
    setBookingRoom(room);
    const roomType = roomTypes.find(t => t.id === room.room_type_id);
    bookingForm.setFieldsValue({
      guest_name: "",
      guest_id_card: "",
      guest_phone: "",
      guest_gender: "unknown",
      expected_check_in: dayjs().add(0, "day").hour(14).minute(0).second(0),
      expected_check_out: dayjs().add(1, "day").hour(12).minute(0).second(0),
      deposit: 200,
      room_price: roomType?.base_price || 0,
      remark: "",
    });
    setBookingModalOpen(true);
  };

  const handleBookingSubmit = async () => {
    const values = await bookingForm.validateFields();
    setBookingLoading(true);
    try {
      const payload = {
        guest_name: values.guest_name,
        guest_id_card: values.guest_id_card,
        guest_phone: values.guest_phone || "",
        guest_gender: values.guest_gender || "unknown",
        room_id: bookingRoom.id,
        source: "walk_in",
        expected_check_in: values.expected_check_in.toISOString(),
        expected_check_out: values.expected_check_out.toISOString(),
        deposit: values.deposit || 0,
        room_price: values.room_price || 0,
        remark: values.remark || "",
      };
      await createBooking(payload);
      const nights = values.expected_check_out.diff(values.expected_check_in, "day");
      message.success(`${bookingRoom.room_number} 已预定成功！${values.guest_name}，${nights}晚，¥${payload.room_price * Math.max(nights, 1)}`);
      setBookingModalOpen(false);
      loadRooms();
    } catch (e) {
      message.error(e.response?.data?.detail || "预定失败");
    }
    setBookingLoading(false);
  };

  const floors = [3, 4, 5];
  const getFloorRooms = (floor) => rooms.filter(r => r.floor === floor).sort((a, b) => a.room_number.localeCompare(b.room_number));

  const formatTimeRange = (room) => {
    if (!room.status_since && !room.status_until) return null;
    return {
      since: room.status_since ? dayjs(room.status_since).format("MM/DD HH:mm") : "未知",
      until: room.status_until ? dayjs(room.status_until).format("MM/DD HH:mm") : "未定",
    };
  };

  if (loading) return <Spin size="large" style={{ display: "block", margin: "100px auto" }} />;

  return (
    <div>
      <div style={{ marginBottom: 16, display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap" }}>
        <Select placeholder="楼层筛选" allowClear style={{ width: 120 }} onChange={setFloorFilter} options={floors.map(f => ({ value: f, label: `${f}楼` }))} />
        <Select placeholder="状态筛选" allowClear style={{ width: 120 }} onChange={setStatusFilter} options={Object.entries(statusLabels).map(([k, v]) => ({ value: k, label: v }))} />
        <Button type="primary" icon={<PlusOutlined />} onClick={() => { setEditingRoom(null); form.resetFields(); setModalOpen(true); }}>添加房间</Button>
        <Tooltip title="刷新房间状态">
          <Button icon={<ReloadOutlined />} onClick={() => loadRooms()}>刷新</Button>
        </Tooltip>
        {lastRefresh && <span style={{ fontSize: 12, color: "#999" }}>上次刷新: {dayjs(lastRefresh).format("HH:mm:ss")}</span>}
        <div style={{ marginLeft: "auto", display: "flex", gap: 14, flexWrap: "wrap" }}>
          {Object.entries(statusLabels).map(([k, v]) => (
            <span key={k} style={{ fontSize: 12.5, color: "#6b756f" }}>
              <span className="legend-dot" style={{ background: statusColors[k] }} />{v}
            </span>
          ))}
        </div>
      </div>
      <Tabs activeKey={activeTab} onChange={setActiveTab} items={floors.map(floor => ({
        key: String(floor), label: <span><EnvironmentOutlined /> {floor}楼</span>,
        children: (
          <Row gutter={[12, 12]}>
            {getFloorRooms(floor).map((room, idx) => {
              const isAvailable = room.status === "available";
              const timeRange = formatTimeRange(room);
              return (
              <Col key={room.id} xs={12} sm={8} md={6} lg={4}>
                <div className={`room-tile st-${room.status}`} style={{ animationDelay: `${idx * 30}ms` }} onClick={() => handleRoomClick(room)}>
                  <div className="rt-head">
                    <span className="rt-num">{room.room_number}</span>
                    <span className="rt-status">{statusLabels[room.status]}</span>
                  </div>
                  <div className="rt-type">{room.room_type?.name || "-"}</div>
                  <div className="rt-price">¥{room.room_type?.base_price ?? "-"}<span style={{ fontFamily: "var(--font-body)", fontSize: 11, color: "#8a918c" }}>/晚</span></div>
                  {timeRange && (
                    <div className="rt-time" title={`${timeRange.since} ~ ${timeRange.until}`}>
                      <ClockCircleOutlined />
                      <div className="rt-time-range">
                        <span>{timeRange.since}</span>
                        <span>→ {timeRange.until}</span>
                      </div>
                    </div>
                  )}
                  <div className="rt-actions" onClick={e => e.stopPropagation()}>
                    <Tooltip title="编辑房间"><EditOutlined className="rt-edit" onClick={() => handleRoomClick(room)} /></Tooltip>
                    {isAvailable && (
                      <Tooltip title="快速预定">
                        <BookOutlined className="rt-book" onClick={e => handleQuickBook(room, e)} />
                      </Tooltip>
                    )}
                    <Popconfirm
                      title="确认删除"
                      description={`确定要删除房间 ${room.room_number} 吗？`}
                      onConfirm={(e) => { e?.stopPropagation(); handleDelete(room); }}
                      onCancel={(e) => e?.stopPropagation()}
                      okText="删除"
                      cancelText="取消"
                      okButtonProps={{ danger: true }}
                    >
                      <DeleteOutlined className="rt-del" onClick={(e) => e.stopPropagation()} />
                    </Popconfirm>
                  </div>
                </div>
              </Col>
            )})}
          </Row>
        )
      }))} />

      {/* 房间编辑 Modal */}
      <Modal title={editingRoom ? `编辑房间 ${editingRoom.room_number}` : "添加房间"} open={modalOpen} onOk={handleSave} onCancel={() => setModalOpen(false)} width={520}>
        <Form form={form} layout="vertical">
          <Form.Item name="room_number" label="房间号" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="floor" label="楼层" rules={[{ required: true }]}><InputNumber min={1} max={10} style={{ width: "100%" }} /></Form.Item>
          <Form.Item name="room_type_id" label="房型" rules={[{ required: true }]}>
            <Select options={roomTypes.map(t => ({ value: t.id, label: `${t.name} (¥${t.base_price})` }))} />
          </Form.Item>
          {editingRoom && (
            <>
              <Form.Item name="status" label="状态">
                <Select
                  options={Object.entries(statusLabels).map(([k, v]) => ({ value: k, label: v }))}
                  onChange={(val) => form.setFieldValue("_status_val", val)}
                />
              </Form.Item>
              <Form.Item name="status_change_reason" label="状态变更原因">
                <Input.TextArea rows={2} placeholder={
                  form.getFieldValue("_status_val") === "maintenance"
                    ? "请填写故障描述（如：空调不制冷、马桶堵塞等），将自动创建维修工单"
                    : form.getFieldValue("_status_val") === "dirty"
                    ? "请填写脏房原因（如：客人退房、临时打扫等），将自动创建清洁任务"
                    : "请填写状态变更原因（如：客人提前离店/订单调整等）"
                } />
              </Form.Item>
              <Row gutter={12}>
                <Col span={12}>
                  <Form.Item name="status_since" label="状态开始时间">
                    <DatePicker showTime format="YYYY-MM-DD HH:mm" style={{ width: "100%" }} placeholder="自动或手动选择" />
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item name="status_until" label="状态结束时间">
                    <DatePicker showTime format="YYYY-MM-DD HH:mm" style={{ width: "100%" }} placeholder="预计结束时间" />
                  </Form.Item>
                </Col>
              </Row>
            </>
          )}
          <Form.Item name="features" label="特征"><Input placeholder="如: 朝南, 带阳台" /></Form.Item>
        </Form>
      </Modal>

      {/* 快速预定 Modal */}
      <Modal
        title={bookingRoom ? `快速预定 - ${bookingRoom.room_number} (${bookingRoom.room_type?.name || ""})` : "快速预定"}
        open={bookingModalOpen}
        onOk={handleBookingSubmit}
        onCancel={() => setBookingModalOpen(false)}
        confirmLoading={bookingLoading}
        okText="确认预定"
        width={560}
        destroyOnClose
      >
        <Form form={bookingForm} layout="vertical" preserve={false}>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="guest_name" label="客人姓名" rules={[{ required: true, message: "请输入客人姓名" }]}>
                <Input prefix={<UserOutlined />} placeholder="姓名" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="guest_gender" label="性别">
                <Radio.Group>
                  <Radio value="male">男</Radio>
                  <Radio value="female">女</Radio>
                  <Radio value="unknown">未知</Radio>
                </Radio.Group>
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="guest_id_card" label="身份证号" rules={[{ required: true, message: "请输入身份证号" }]}>
                <Input prefix={<IdcardOutlined />} placeholder="18位身份证号" maxLength={18} />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="guest_phone" label="手机号">
                <Input prefix={<PhoneOutlined />} placeholder="手机号（选填）" maxLength={11} />
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="expected_check_in" label="预计入住时间" rules={[{ required: true }]}>
                <DatePicker showTime format="YYYY-MM-DD HH:mm" style={{ width: "100%" }} />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="expected_check_out" label="预计退房时间" rules={[{ required: true }]}>
                <DatePicker showTime format="YYYY-MM-DD HH:mm" style={{ width: "100%" }} />
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col span={8}>
              <Form.Item name="room_price" label="房价/晚 (¥)">
                <InputNumber min={0} style={{ width: "100%" }} prefix="¥" />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item name="deposit" label="押金 (¥)">
                <InputNumber min={0} style={{ width: "100%" }} prefix="¥" />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item name="remark" label="备注">
                <Input placeholder="备注信息" />
              </Form.Item>
            </Col>
          </Row>
          <div style={{ fontSize: 12, color: "#999", marginTop: -8 }}>
            预定后房间状态将自动变为「已预订」，客人到店后在「前台接待」办理入住
          </div>
        </Form>
      </Modal>
    </div>
  );
}
