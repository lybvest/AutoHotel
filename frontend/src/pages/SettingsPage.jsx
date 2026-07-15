import { useState, useEffect } from 'react';
import { Card, Form, Input, InputNumber, Select, Button, message, Spin, Divider, Table, Tag, Modal, Popconfirm } from 'antd';
import { getRoomTypes, getRooms } from '../api';
import api from '../api';

export default function SettingsPage() {
  const [loading, setLoading] = useState(true);
  const [configs, setConfigs] = useState({});
  const [configForm] = Form.useForm();

  // 房型管理
  const [roomTypes, setRoomTypes] = useState([]);
  const [rooms, setRooms] = useState([]);
  const [typeModalOpen, setTypeModalOpen] = useState(false);
  const [editingType, setEditingType] = useState(null);
  const [typeForm] = Form.useForm();

  useEffect(() => {
    const load = async () => {
      try {
        const [cfgRes, typesRes, roomsRes] = await Promise.all([
          api.get('/system/configs'),
          getRoomTypes(),
          getRooms(),
        ]);
        const map = {};
        cfgRes.data.forEach(c => { map[c.key] = c.value; });
        setConfigs(map);
        configForm.setFieldsValue({
          hotel_name: map.hotel_name || '',
          curfew_enabled: map.curfew_enabled === 'true',
          curfew_start: map.curfew_start || '00:00',
          curfew_end: map.curfew_end || '06:00',
        });
        setRoomTypes(typesRes.data);
        setRooms(roomsRes.data);
      } catch (e) { console.error(e); }
      setLoading(false);
    };
    load();
  }, []);

  const handleSaveConfig = async (values) => {
    try {
      for (const [key, value] of Object.entries(values)) {
        await api.put(`/system/configs/${key}`, { value: String(value) });
      }
      message.success('配置已保存');
    } catch (e) { message.error('保存失败'); }
  };

  // 房型 CRUD
  const handleSaveType = async () => {
    const values = await typeForm.validateFields();
    try {
      if (editingType) {
        await api.put(`/rooms/types/${editingType.id}`, values);
        message.success('房型已更新');
      } else {
        await api.post('/rooms/types', values);
        message.success('房型已添加');
      }
      setTypeModalOpen(false);
      const res = await getRoomTypes();
      setRoomTypes(res.data);
    } catch (e) { message.error('操作失败'); }
  };

  const handleDeleteType = async (id) => {
    try {
      await api.delete(`/rooms/types/${id}`);
      message.success('房型已删除');
      const res = await getRoomTypes();
      setRoomTypes(res.data);
    } catch (e) { message.error('删除失败，可能有房间在使用此房型'); }
  };

  // 统计每个房型有多少房间
  const getTypeRoomCount = (typeId) => rooms.filter(r => r.room_type_id === typeId).length;

  if (loading) return <Spin size="large" style={{ display: 'block', margin: '100px auto' }} />;

  return (
    <div>
      {/* 房型管理 */}
      <Card title="房型管理" extra={<Button type="primary" onClick={() => { setEditingType(null); typeForm.resetFields(); setTypeModalOpen(true); }}>添加房型</Button>} style={{ marginBottom: 16 }}>
        <Table dataSource={roomTypes} rowKey="id" size="small" pagination={false}
          columns={[
            { title: '名称', dataIndex: 'name', key: 'name' },
            { title: '编码', dataIndex: 'code', key: 'code', render: v => <Tag>{v}</Tag> },
            { title: '基础房价', dataIndex: 'base_price', key: 'price', render: v => `¥${v}` },
            { title: '可住人数', dataIndex: 'capacity', key: 'capacity', render: v => `${v}人` },
            { title: '设施', dataIndex: 'amenities', key: 'amenities', render: v => { try { return JSON.parse(v).join(', '); } catch { return v; } } },
            { title: '房间数', key: 'count', render: (_, r) => getTypeRoomCount(r.id) },
            { title: '操作', key: 'action', render: (_, r) => (
              <div style={{ display: 'flex', gap: 8 }}>
                <Button size="small" onClick={() => { setEditingType(r); typeForm.setFieldsValue(r); setTypeModalOpen(true); }}>编辑</Button>
                <Popconfirm title="确定删除此房型？" onConfirm={() => handleDeleteType(r.id)}>
                  <Button size="small" danger>删除</Button>
                </Popconfirm>
              </div>
            )},
          ]}
        />
      </Card>

      {/* 系统设置 */}
      <Card title="酒店设置" style={{ marginBottom: 16 }}>
        <Form form={configForm} layout="vertical" onFinish={handleSaveConfig} style={{ maxWidth: 600 }}>
          <Form.Item name="hotel_name" label="酒店名称"><Input /></Form.Item>
          <Divider>宵禁设置</Divider>
          <Form.Item name="curfew_enabled" label="启用宵禁" valuePropName="checked">
            <Select options={[{ value: 'true', label: '启用' }, { value: 'false', label: '禁用' }]} style={{ width: 120 }} />
          </Form.Item>
          <Form.Item name="curfew_start" label="宵禁开始时间"><Input placeholder="00:00" /></Form.Item>
          <Form.Item name="curfew_end" label="宵禁结束时间"><Input placeholder="06:00" /></Form.Item>
          <Form.Item><Button type="primary" htmlType="submit">保存设置</Button></Form.Item>
        </Form>
      </Card>

      {/* OTA 状态 */}
      <Card title="OTA 平台对接状态">
        <div style={{ display: 'flex', gap: 16 }}>
          {['美团', '飞猪', '携程'].map(p => (
            <Card key={p} size="small" style={{ flex: 1 }} title={p}>
              <div style={{ color: '#888' }}>待配置 API 密钥</div>
              <div style={{ fontSize: 12, marginTop: 8 }}>
                在 <code>.env</code> 文件中配置对应 API_KEY 和 API_SECRET
              </div>
            </Card>
          ))}
        </div>
      </Card>

      <Modal title={editingType ? '编辑房型' : '添加房型'} open={typeModalOpen} onOk={handleSaveType} onCancel={() => setTypeModalOpen(false)}>
        <Form form={typeForm} layout="vertical">
          <Form.Item name="name" label="房型名称" rules={[{ required: true }]}><Input placeholder="如: 豪华双床房" /></Form.Item>
          <Form.Item name="code" label="房型编码" rules={[{ required: true }]}><Input placeholder="如: DLX_TWIN" /></Form.Item>
          <Form.Item name="base_price" label="基础房价" rules={[{ required: true }]}><InputNumber min={0} prefix="¥" style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="capacity" label="可住人数"><InputNumber min={1} max={10} style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="amenities" label="设施（JSON数组）"><Input placeholder='["WiFi","空调","电视","独立卫浴","阳台"]' /></Form.Item>
          <Form.Item name="description" label="描述"><Input.TextArea rows={2} /></Form.Item>
        </Form>
      

      {/* 通知配置 */}
      <Card title="通知配置" style={{ marginBottom: 16 }}>
        <div style={{ maxWidth: 600 }}>
          <p style={{ color: '#888' }}>配置微信企业微信群机器人和飞书机器人 Webhook 地址，系统将自动推送清洁任务、预警通知等。</p>
          <p style={{ color: '#888' }}>当前配置在 <code>.env</code> 文件中修改：<code>WECHAT_WEBHOOK_URL</code> 和 <code>FEISHU_WEBHOOK_URL</code></p>
          <p style={{ color: '#faad14' }}>提示：修改后需重启后端服务生效</p>
        </div>
      </Card>
</Modal>
    </div>
  );
}
