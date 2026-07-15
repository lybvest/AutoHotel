import { useState, useEffect } from 'react';
import { Card, Table, Button, Tag, Modal, Form, Input, InputNumber, message, Spin, Select, Space } from 'antd';
import { ToolOutlined, PlusOutlined, PlayCircleOutlined, CheckCircleOutlined, VerifiedOutlined, ReloadOutlined } from '@ant-design/icons';
import api from '../api';
import dayjs from 'dayjs';

const statusColor = { pending: 'orange', in_progress: 'blue', completed: 'green', verified: 'purple' };
const statusLabel = { pending: '待维修', in_progress: '维修中', completed: '已完成', verified: '已验收' };

export default function MaintenancePage() {
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [startModalOpen, setStartModalOpen] = useState(false);
  const [completeModalOpen, setCompleteModalOpen] = useState(false);
  const [selectedOrder, setSelectedOrder] = useState(null);
  const [form] = Form.useForm();
  const [startForm] = Form.useForm();
  const [completeForm] = Form.useForm();
  const [rooms, setRooms] = useState([]);

  const loadOrders = async () => {
    setLoading(true);
    try {
      const res = await api.get('/operations/maintenance');
      setOrders(res.data);
    } catch (e) {}
    setLoading(false);
  };

  useEffect(() => { loadOrders(); const t = setInterval(loadOrders, 30000); return () => clearInterval(t); }, []);

  const handleCreate = async (values) => {
    try {
      await api.post('/operations/maintenance', values);
      message.success('维修工单已创建');
      setModalOpen(false);
      form.resetFields();
      loadOrders();
    } catch (e) { message.error('创建失败'); }
  };

  const handleStart = async () => {
    const values = await startForm.validateFields();
    try {
      await api.post('/operations/maintenance/' + selectedOrder.id + '/start', null, { params: { assigned_to: values.assigned_to } });
      message.success('已开始维修');
      setStartModalOpen(false);
      loadOrders();
    } catch (e) {}
  };

  const handleComplete = async () => {
    const values = await completeForm.validateFields();
    try {
      await api.post('/operations/maintenance/' + selectedOrder.id + '/complete', null, { params: { cost: values.cost || 0, remark: values.remark || '' } });
      message.success('维修完成');
      setCompleteModalOpen(false);
      loadOrders();
    } catch (e) {}
  };

  const handleVerify = async (id) => {
    try { await api.post('/operations/maintenance/' + id + '/verify'); message.success('已验收，房间已归位'); loadOrders(); } catch (e) {}
  };

  const columns = [
    { title: '房间', key: 'room', render: (_, r) => r.room?.room_number || r.room_id?.slice(-6) || '-' },
    { title: '房型', key: 'type', render: (_, r) => r.room?.room_type?.name || '-' },
    { title: '故障描述', dataIndex: 'issue', key: 'issue' },
    { title: '报修人', dataIndex: 'reporter', key: 'reporter', render: v => v || '-' },
    { title: '状态', dataIndex: 'status', key: 'status', render: v => <Tag color={statusColor[v]}>{statusLabel[v]}</Tag> },
    { title: '维修员', dataIndex: 'assigned_to', key: 'worker', render: v => v || '-' },
    { title: '费用', dataIndex: 'cost', key: 'cost', render: v => v ? '¥' + v : '-' },
    { title: '创建时间', dataIndex: 'created_at', key: 'created', render: v => dayjs(v).format('MM-DD HH:mm') },
    { title: '操作', key: 'action', render: (_, r) => (
      <Space size={4}>
        {r.status === 'pending' && <Button size='small' icon={<PlayCircleOutlined />} onClick={() => { setSelectedOrder(r); startForm.resetFields(); setStartModalOpen(true); }}>开始</Button>}
        {r.status === 'in_progress' && <Button size='small' icon={<CheckCircleOutlined />} onClick={() => { setSelectedOrder(r); completeForm.resetFields(); setCompleteModalOpen(true); }} style={{ background: '#52c41a', borderColor: '#52c41a', color: '#fff' }}>完成</Button>}
        {r.status === 'completed' && <Button size='small' icon={<VerifiedOutlined />} onClick={() => handleVerify(r.id)}>验收</Button>}
      </Space>
    )},
  ];

  return (
    <div>
      <Card title={<><ToolOutlined /> 维修工单</>} extra={
        <Space>
          <Button icon={<ReloadOutlined />} onClick={loadOrders}>刷新</Button>
          <Button type='primary' icon={<PlusOutlined />} onClick={() => { setModalOpen(true); api.get('/rooms').then(r => setRooms(r.data)); }}>报修</Button>
        </Space>
      }>
        {loading ? <Spin /> : <Table dataSource={orders} columns={columns} rowKey='id' size='small' pagination={false}
          locale={{ emptyText: '暂无维修工单' }} />}
      </Card>

      <Modal title='新建维修工单' open={modalOpen} onOk={() => form.submit()} onCancel={() => setModalOpen(false)}>
        <Form form={form} layout='vertical' onFinish={handleCreate}>
          <Form.Item name='room_id' label='房间' rules={[{ required: true }]}>
            <Select showSearch options={rooms.map(r => ({ value: r.id, label: r.room_number + ' (' + (r.room_type?.name || '') + ')' }))} />
          </Form.Item>
          <Form.Item name='issue' label='故障描述' rules={[{ required: true }]}><Input.TextArea rows={3} /></Form.Item>
          <Form.Item name='reporter' label='报修人'><Input /></Form.Item>
        </Form>
      </Modal>

      <Modal title='开始维修' open={startModalOpen} onOk={handleStart} onCancel={() => setStartModalOpen(false)}>
        <Form form={startForm} layout='vertical'>
          <Form.Item name='assigned_to' label='维修员' rules={[{ required: true, message: '请输入维修员姓名' }]}>
            <Input placeholder='维修员姓名' />
          </Form.Item>
        </Form>
      </Modal>

      <Modal title='维修完成' open={completeModalOpen} onOk={handleComplete} onCancel={() => setCompleteModalOpen(false)}>
        <Form form={completeForm} layout='vertical'>
          <Form.Item name='cost' label='维修费用 (¥)'>
            <InputNumber min={0} style={{ width: '100%' }} placeholder='0' />
          </Form.Item>
          <Form.Item name='remark' label='备注'>
            <Input.TextArea rows={2} placeholder='维修备注' />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
