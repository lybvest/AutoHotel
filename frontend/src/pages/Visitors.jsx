import { useState, useEffect } from 'react';
import { Card, Table, Button, Tag, Modal, Form, Input, Select, message, Spin, Descriptions } from 'antd';
import { TeamOutlined, LogoutOutlined } from '@ant-design/icons';
import { getVisitors, createVisitor, visitorCheckOut, getRooms, searchGuests } from '../api';
import dayjs from 'dayjs';

export default function Visitors() {
  const [visitors, setVisitors] = useState([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [form] = Form.useForm();
  const [rooms, setRooms] = useState([]);
  const [guests, setGuests] = useState([]);

  const loadVisitors = async () => {
    setLoading(true);
    try {
      const res = await getVisitors();
      setVisitors(res.data);
    } catch (e) {}
    setLoading(false);
  };

  useEffect(() => { loadVisitors(); }, []);

  const handleRegister = async (values) => {
    try {
      await createVisitor(values);
      message.success('访客登记成功');
      setModalOpen(false);
      form.resetFields();
      loadVisitors();
    } catch (e) { message.error('登记失败'); }
  };

  const handleCheckOut = async (id) => {
    try {
      await visitorCheckOut(id);
      message.success('访客已离开');
      loadVisitors();
    } catch (e) { message.error('操作失败'); }
  };

  const columns = [
    { title: '姓名', dataIndex: 'name', key: 'name' },
    { title: '身份证', dataIndex: 'id_card_number', key: 'id_card', render: v => v || '-' },
    { title: '手机', dataIndex: 'phone', key: 'phone', render: v => v || '-' },
    { title: '访问事由', dataIndex: 'visit_reason', key: 'reason', render: v => v || '-' },
    { title: '进入时间', key: 'in', render: (_, r) => dayjs(r.check_in_time).format('MM-DD HH:mm') },
    { title: '状态', dataIndex: 'is_inside', key: 'inside', render: v => v ? <Tag color="green">在店</Tag> : <Tag color="default">已离开</Tag> },
    { title: '操作', key: 'action', render: (_, r) => r.is_inside && (
      <Button type="primary" danger size="small" icon={<LogoutOutlined />} onClick={() => handleCheckOut(r.id)}>办理离开</Button>
    )},
  ];

  return (
    <div>
      <Card title="访客管理" extra={<Button type="primary" icon={<TeamOutlined />} onClick={() => { setModalOpen(true); getRooms().then(r => setRooms(r.data)); }}>登记访客</Button>}>
        {loading ? <Spin /> : <Table dataSource={visitors} columns={columns} rowKey="id" size="small" pagination={{ pageSize: 20 }} />}
      </Card>
      <Modal title="访客登记" open={modalOpen} onOk={() => form.submit()} onCancel={() => setModalOpen(false)}>
        <Form form={form} layout="vertical" onFinish={handleRegister}>
          <Form.Item name="name" label="姓名" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="id_card_number" label="身份证号"><Input /></Form.Item>
          <Form.Item name="phone" label="手机号"><Input /></Form.Item>
          <Form.Item name="guest_id" label="关联住客（可选）">
            <Select showSearch filterOption={false} onSearch={async (v) => { if (v) { const r = await searchGuests(v); setGuests(r.data); } }}
              options={guests.map(g => ({ value: g.id, label: `${g.name} (${g.id_card_number})` }))} />
          </Form.Item>
          <Form.Item name="room_id" label="访问房间（可选）">
            <Select options={rooms.map(r => ({ value: r.id, label: `${r.room_number} (${r.room_type?.name || ''})` }))} />
          </Form.Item>
          <Form.Item name="visit_reason" label="访问事由"><Input /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
