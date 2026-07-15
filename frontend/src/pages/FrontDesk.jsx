import { useState, useEffect } from 'react';
import { Card, Form, Input, Select, DatePicker, InputNumber, Button, message, Table, Tag, Modal, Descriptions, Row, Col, Badge, Tooltip } from 'antd';
import { UserAddOutlined, SearchOutlined, LoginOutlined, LogoutOutlined, BulbOutlined, StarOutlined, CameraOutlined } from '@ant-design/icons';
import { searchGuests, getGuestByIdCard, createBooking, checkIn, checkOut, getBookings } from '../api';
import FaceCapture from '../components/FaceCapture';
import api from '../api';
import dayjs from 'dayjs';

const { RangePicker } = DatePicker;

export default function FrontDesk() {
  const [guestData, setGuestData] = useState(null);
  const [recommendations, setRecommendations] = useState([]);
  const [activeBookings, setActiveBookings] = useState([]);
  const [idCardInput, setIdCardInput] = useState('');
  const [checkInForm] = Form.useForm();
  const [checkOutModal, setCheckOutModal] = useState(false);
  const [selectedBooking, setSelectedBooking] = useState(null);
  const [loading, setLoading] = useState(false);
  const [selectedRoom, setSelectedRoom] = useState(null);
  const [faceData, setFaceData] = useState(null);

  const handleIdCardSearch = async () => {
    if (!idCardInput) return;
    setLoading(true);
    try {
      const res = await getGuestByIdCard(idCardInput);
      setGuestData(res.data);
      // 加载智能推荐
      const rec = await api.get('/smart/recommend-rooms', { params: { guest_id_card: idCardInput } });
      setRecommendations(rec.data);
      message.success('客人信息已加载，已推荐最佳房间');
    } catch (e) {
      setGuestData(null);
      setRecommendations([]);
      // 没找到客人，仍然推荐房间
      try {
        const rec = await api.get('/smart/recommend-rooms');
        setRecommendations(rec.data);
      } catch {}
      message.warning('新客人，将创建档案');
    }
    setLoading(false);
  };

  const loadActiveBookings = async () => {
    try {
      const res = await getBookings({ status: 'checked_in' });
      setActiveBookings(res.data);
    } catch (e) {}
  };

  useEffect(() => { loadActiveBookings(); }, []);

  // ID card search is triggered by onChange handler when length reaches 18

  const selectRoom = (room) => {
    setSelectedRoom(room);
    checkInForm.setFieldsValue({
      room_id: room.room_id,
      room_price: room.base_price,
      date_range: [dayjs(), dayjs().add(1, 'day')],
      payment_method: 'cash',
    });
  };

  const handleCheckIn = async (values) => {
    try {
      const [checkIn, checkOut] = values.date_range;
      const booking = await createBooking({
        guest_name: guestData?.name || values.guest_name,
        guest_id_card: guestData?.id_card_number || idCardInput,
        guest_phone: values.guest_phone || '',
        guest_gender: 'unknown',
        room_id: values.room_id,
        source: 'walk_in',
        expected_check_in: checkIn.toISOString(),
        expected_check_out: checkOut.toISOString(),
        deposit: values.deposit || 0,
        room_price: values.room_price || 0,
        remark: values.remark || '',
        face_encoding: faceData?.face_encoding || null,
        face_image_base64: faceData?.face_image_base64 || null,
      });
      const result = await checkIn(booking.data.id, { payment_method: values.payment_method || 'cash' });
      message.success(result.data.message || '入住成功');
      checkInForm.resetFields();
      setGuestData(null);
      setIdCardInput('');
      setRecommendations([]);
      setSelectedRoom(null);
      setFaceData(null);
      loadActiveBookings();
    } catch (e) {
      message.error(e.response?.data?.detail || '入住失败');
    }
  };

  const handleCheckOut = async () => {
    try {
      const result = await checkOut(selectedBooking.id, {});
      message.success(result.data.message || '退房成功');
      setCheckOutModal(false);
      setSelectedBooking(null);
      loadActiveBookings();
    } catch (e) {
      message.error(e.response?.data?.detail || '退房失败');
    }
  };

  const activeColumns = [
    { title: '房间', dataIndex: ['room', 'room_number'], key: 'room' },
    { title: '客人', dataIndex: ['guest', 'name'], key: 'guest' },
    { title: '身份证', dataIndex: ['guest', 'id_card_number'], key: 'id_card' },
    { title: '入住时间', key: 'check_in', render: (_, r) => r.check_in_time ? dayjs(r.check_in_time).format('MM-DD HH:mm') : '-' },
    { title: '预计退房', key: 'expected', render: (_, r) => dayjs(r.expected_check_out).format('MM-DD HH:mm') },
    { title: '操作', key: 'action', render: (_, r) => (
      <Button type="primary" danger size="small" icon={<LogoutOutlined />} onClick={() => { setSelectedBooking(r); setCheckOutModal(true); }}>退房</Button>
    )},
  ];

  return (
    <div>
      <Card title={<><UserAddOutlined /> 前台接待</>} style={{ marginBottom: 24 }}>
        <div style={{ display: 'flex', gap: 16, marginBottom: 16, alignItems: 'center' }}>
          <Input placeholder="刷身份证或手动输入身份证号" value={idCardInput}
            onPressEnter={handleIdCardSearch} onChange={e => { const v = e.target.value; setIdCardInput(v); if (v.length === 18) handleIdCardSearch(); }} style={{ width: 280 }} size="large" prefix={<SearchOutlined />} />
          <Button type="primary" size="large" onClick={handleIdCardSearch} loading={loading}>查询</Button>
        </div>

        {guestData && (
          <Card size="small" style={{ marginBottom: 16, background: '#f6ffed' }}>
            <Descriptions size="small" column={4}>
              <Descriptions.Item label="姓名">{guestData.name}</Descriptions.Item>
              <Descriptions.Item label="身份证">{guestData.id_card_number}</Descriptions.Item>
              <Descriptions.Item label="性别">{guestData.gender === 'male' ? '男' : guestData.gender === 'female' ? '女' : '未知'}</Descriptions.Item>
              <Descriptions.Item label="手机">{guestData.phone || '-'}</Descriptions.Item>
            </Descriptions>
            {guestData.is_blacklisted && <Tag color="red">黑名单: {guestData.blacklist_reason}</Tag>}
          </Card>
        )}

        {/* 人脸采集 */}
        {idCardInput.length === 18 && (
          <Card size="small" title={<><CameraOutlined /> 人脸采集录入</>} style={{ marginBottom: 16, background: "#f0f5ff" }}>
            <FaceCapture
              guestIdCard={idCardInput}
              onFaceCaptured={(data) => setFaceData(data)}
              onFaceMatched={(data) => {
                if (data.guest_name) {
                  message.success(`人脸匹配: ${data.guest_name}`);
                }
              }}
            />
            {faceData && (
              <Tag color={faceData.is_match ? "green" : "blue"} style={{ marginTop: 8 }}>
                {faceData.is_match ? "已匹配已有客人" : "新客人，人脸已采集"}
              </Tag>
            )}
          </Card>
        )}
        
        {/* 智能推荐房间 */}
        {recommendations.length > 0 && (
          <Card size="small" title={<><BulbOutlined /> 智能推荐房间（点击选择）</>} style={{ marginBottom: 16, background: '#fffbe6' }}>
            <Row gutter={[8, 8]}>
              {recommendations.map(r => (
                <Col key={r.room_id} span={4}>
                  <Card
                    hoverable
                    size="small"
                    onClick={() => selectRoom(r)}
                    style={{
                      border: selectedRoom?.room_id === r.room_id ? '2px solid #1890ff' : '1px solid #d9d9d9',
                      background: r.is_dirty ? '#fff2f0' : '#fff',
                      position: 'relative',
                    }}
                  >
                    {r.score >= 100 && <Badge.Ribbon text="最佳" color="gold" style={{ top: -8 }} />}
                    <div style={{ textAlign: 'center' }}>
                      <div style={{ fontSize: 18, fontWeight: 'bold' }}>{r.room_number}</div>
                      <div style={{ fontSize: 11, color: '#666' }}>{r.room_type_name}</div>
                      <div style={{ fontSize: 11, color: '#888' }}>{r.floor}楼 · ¥{r.base_price}/晚</div>
                      {r.is_dirty && <Tag color="orange" style={{ fontSize: 10 }}>待打扫</Tag>}
                      <Tooltip title={`评分: ${r.score}`}>
                        <StarOutlined style={{ color: r.score >= 100 ? '#faad14' : '#d9d9d9', fontSize: 12 }} />
                      </Tooltip>
                    </div>
                  </Card>
                </Col>
              ))}
            </Row>
          </Card>
        )}

        <Form form={checkInForm} layout="inline" onFinish={handleCheckIn} style={{ flexWrap: 'wrap', gap: 8 }}>
          {!guestData && <Form.Item name="guest_name" label="姓名" rules={[{ required: true }]}><Input /></Form.Item>}
          <Form.Item name="guest_phone" label="手机"><Input style={{ width: 130 }} /></Form.Item>
          <Form.Item name="room_id" label="房间" rules={[{ required: true }]} style={{ display: 'none' }}>
            <Input />
          </Form.Item>
          {selectedRoom && (
            <Tag color="blue" style={{ padding: '4px 12px', fontSize: 14, lineHeight: '32px' }}>
              已选: {selectedRoom.room_number} ({selectedRoom.room_type_name})
            </Tag>
          )}
          <Form.Item name="room_price" label="房价/晚"><InputNumber min={0} prefix="¥" /></Form.Item>
          <Form.Item name="deposit" label="押金"><InputNumber min={0} prefix="¥" /></Form.Item>
          <Form.Item name="payment_method" label="支付">
            <Select style={{ width: 100 }} options={[{ value: 'cash', label: '现金' }, { value: 'wechat', label: '微信' }, { value: 'alipay', label: '支付宝' }]} />
          </Form.Item>
          <Form.Item name="date_range" label="入住-退房" rules={[{ required: true }]}>
            <RangePicker showTime format="YYYY-MM-DD HH:mm" />
          </Form.Item>
          <Form.Item name="remark" label="备注"><Input style={{ width: 120 }} /></Form.Item>
          <Form.Item><Button type="primary" htmlType="submit" icon={<LoginOutlined />} size="large">办理入住</Button></Form.Item>
        </Form>
      </Card>

      <Card title={<><LogoutOutlined /> 在住客人 ({activeBookings.length})</>}>
        <Table dataSource={activeBookings} columns={activeColumns} rowKey="id" size="small" pagination={false} />
      </Card>

      <Modal title="确认退房" open={checkOutModal} onOk={handleCheckOut} onCancel={() => setCheckOutModal(false)} okText="确认退房" cancelText="取消">
        {selectedBooking && (
          <Descriptions column={2}>
            <Descriptions.Item label="房间">{selectedBooking.room?.room_number}</Descriptions.Item>
            <Descriptions.Item label="客人">{selectedBooking.guest?.name}</Descriptions.Item>
            <Descriptions.Item label="入住时间">{selectedBooking.check_in_time ? dayjs(selectedBooking.check_in_time).format('MM-DD HH:mm') : '-'}</Descriptions.Item>
            <Descriptions.Item label="金额">¥{selectedBooking.total_price || 0}</Descriptions.Item>
          </Descriptions>
        )}
      </Modal>
    </div>
  );
}
