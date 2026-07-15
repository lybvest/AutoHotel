import { useState, useEffect } from 'react';
import { Card, Table, Button, Modal, Form, Input, InputNumber, message, Tag, Space, Statistic, Row, Col } from 'antd';
import { PlusOutlined, WalletOutlined, MinusOutlined } from '@ant-design/icons';
import api from '../api';
import dayjs from 'dayjs';

export default function DepositManagement() {
  const [bookings, setBookings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedBooking, setSelectedBooking] = useState(null);
  const [depositData, setDepositData] = useState({ balance: 0, history: [] });
  const [modalOpen, setModalOpen] = useState(false);
  const [actionType, setActionType] = useState('charge');
  const [form] = Form.useForm();

  const loadBookings = async () => {
    setLoading(true);
    try {
      const res = await api.get('/bookings', { params: { limit: 200 } });
      setBookings(res.data.filter(b => b.status === 'checked_in' || b.status === 'checked_out'));
    } catch (e) {}
    setLoading(false);
  };

  useEffect(() => { loadBookings(); const t = setInterval(loadBookings, 30000); return () => clearInterval(t); }, []);

  const loadDeposit = async (bookingId) => {
    try {
      const res = await api.get('/operations/deposit/' + bookingId);
      setDepositData(res.data);
    } catch (e) {}
  };

  const handleSelect = async (booking) => {
    setSelectedBooking(booking);
    await loadDeposit(booking.id);
  };

  const handleAction = async () => {
    const values = await form.validateFields();
    try {
      const endpoint = actionType === 'charge' ? '/operations/deposit/charge' : '/operations/deposit/deduct';
      await api.post(endpoint, {
        booking_id: selectedBooking.id,
        amount: values.amount,
        reason: values.reason || ''
      });
      message.success(actionType === 'charge' ? '押金已收取' : '扣款已执行');
      setModalOpen(false);
      await loadDeposit(selectedBooking.id);
    } catch (e) { message.error('操作失败'); }
  };

  const columns = [
    { title: '订单号', dataIndex: 'booking_no', width: 150 },
    { title: '房间', render: (_, r) => r.room?.room_number || '-' },
    { title: '客人', render: (_, r) => r.guest?.name || '-' },
    { title: '状态', dataIndex: 'status', render: v => <Tag color={v === 'checked_in' ? 'green' : 'default'}>{v === 'checked_in' ? '在住' : '已退'}</Tag> },
    { title: '金额', render: (_, r) => '¥' + (r.total_price || 0) },
    { title: '押金', dataIndex: 'deposit', render: v => '¥' + (v || 0) },
    { title: '操作', render: (_, r) => <Button size='small' type='primary' onClick={() => handleSelect(r)}>查看/管理</Button> },
  ];

  const historyColumns = [
    { title: '时间', dataIndex: 'created_at', render: v => v ? dayjs(v).format('MM-DD HH:mm:ss') : '-' },
    { title: '类型', dataIndex: 'record_type', render: v => <Tag color={v === 'charge' ? 'green' : v === 'refund' ? 'blue' : 'red'}>{v === 'charge' ? '收取' : v === 'refund' ? '退还' : '扣款'}</Tag> },
    { title: '金额', dataIndex: 'amount', render: v => <span style={{ color: v >= 0 ? '#52c41a' : '#f5222d', fontWeight: 'bold' }}>{v >= 0 ? '+' : ''}¥{v}</span> },
    { title: '原因', dataIndex: 'reason' },
    { title: '操作人', dataIndex: 'operator' },
  ];

  const roomLabel = selectedBooking ? (selectedBooking.room?.room_number || '') : '';
  const guestLabel = selectedBooking ? (selectedBooking.guest?.name || '') : '';

  return (
    <div>
      <Card title={<><WalletOutlined /> 押金管理</>} style={{ marginBottom: 16 }}>
        <Table dataSource={bookings} columns={columns} rowKey='id' size='small' loading={loading} pagination={{ pageSize: 15 }} />
      </Card>

      {selectedBooking && (
        <Card title={'押金明细 - ' + roomLabel + ' ' + guestLabel}>
          <Row gutter={16} style={{ marginBottom: 16 }}>
            <Col span={6}><Statistic title='已收押金' value={selectedBooking.deposit || 0} prefix='¥' /></Col>
            <Col span={6}><Statistic title='当前余额' value={depositData.balance} prefix='¥' valueStyle={{ color: depositData.balance >= 0 ? '#52c41a' : '#f5222d' }} /></Col>
            <Col span={12}>
              <Space>
                <Button type='primary' icon={<PlusOutlined />} onClick={() => { setActionType('charge'); form.resetFields(); setModalOpen(true); }}>收取押金</Button>
                <Button danger icon={<MinusOutlined />} onClick={() => { setActionType('deduct'); form.resetFields(); setModalOpen(true); }}>扣款/赔偿</Button>
              </Space>
            </Col>
          </Row>
          <Table dataSource={depositData.history} columns={historyColumns} rowKey='id' size='small' pagination={false}
            locale={{ emptyText: '暂无押金流水' }}
          />
        </Card>
      )}

      <Modal title={actionType === 'charge' ? '收取押金' : '扣款/赔偿'} open={modalOpen} onOk={handleAction} onCancel={() => setModalOpen(false)}>
        <Form form={form} layout='vertical'>
          <Form.Item name='amount' label='金额' rules={[{ required: true }]}>
            <InputNumber min={0} prefix='¥' style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name='reason' label='原因'>
            <Input placeholder={actionType === 'charge' ? '如: 现金押金' : '如: 物品损坏赔偿'} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
