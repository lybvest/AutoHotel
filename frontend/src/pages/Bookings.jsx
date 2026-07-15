import { useState, useEffect } from 'react';
import { Card, Table, Tag, Select, Spin, Button, message, Popconfirm } from 'antd';
import { getBookings } from '../api';
import api from '../api';
import dayjs from 'dayjs';

const statusColor = { checked_in: 'green', checked_out: 'default', pending: 'blue', confirmed: 'cyan', cancelled: 'red', no_show: 'orange' };
const statusLabel = { checked_in: '已入住', checked_out: '已退房', pending: '待确认', confirmed: '已确认', cancelled: '已取消', no_show: '未到' };
const sourceLabel = { walk_in: '散客', meituan: '美团', fliggy: '飞猪', ctrip: '携程', phone: '电话', other: '其他' };

export default function Bookings() {
  const [bookings, setBookings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState(null);
  const [sourceFilter, setSourceFilter] = useState(null);

  const loadBookings = async () => {
    setLoading(true);
    try {
      const params = {};
      if (statusFilter) params.status = statusFilter;
      if (sourceFilter) params.source = sourceFilter;
      const res = await getBookings(params);
      setBookings(res.data);
    } catch (e) {}
    setLoading(false);
  };

  useEffect(() => { loadBookings(); }, [statusFilter, sourceFilter]);

  const handleNoShow = async (bookingId) => {
    try {
      await api.post('/bookings/' + bookingId + '/no-show');
      message.success('已标记为未到');
      loadBookings();
    } catch (e) {
      message.error(e.response?.data?.detail || '操作失败');
    }
  };

  const columns = [
    { title: '订单号', dataIndex: 'booking_no', key: 'booking_no', width: 160 },
    { title: '客人', key: 'guest', render: (_, r) => r.guest?.name || '-' },
    { title: '房间', key: 'room', render: (_, r) => r.room?.room_number || '-' },
    { title: '来源', dataIndex: 'source', key: 'source', render: v => <Tag>{sourceLabel[v] || v}</Tag> },
    { title: '状态', dataIndex: 'status', key: 'status', render: v => <Tag color={statusColor[v]}>{statusLabel[v] || v}</Tag> },
    { title: '预计入住', key: 'exp_in', render: (_, r) => dayjs(r.expected_check_in).format('MM-DD HH:mm') },
    { title: '预计退房', key: 'exp_out', render: (_, r) => dayjs(r.expected_check_out).format('MM-DD HH:mm') },
    { title: '金额', key: 'price', render: (_, r) => '¥' + (r.total_price || r.room_price || 0) },
    { title: '操作', key: 'action', width: 100, render: (_, r) =>
      r.status === 'confirmed' ? (
        <Popconfirm title='确定标记为未到？房间将保持已预订状态' onConfirm={() => handleNoShow(r.id)} okText='确认' cancelText='取消'>
          <Button size='small' danger>标记未到</Button>
        </Popconfirm>
      ) : null
    },
  ];

  return (
    <Card title='订单管理' extra={
      <div style={{ display: 'flex', gap: 8 }}>
        <Select placeholder='状态筛选' allowClear style={{ width: 120 }} onChange={setStatusFilter} options={Object.entries(statusLabel).map(([k, v]) => ({ value: k, label: v }))} />
        <Select placeholder='来源筛选' allowClear style={{ width: 120 }} onChange={setSourceFilter} options={Object.entries(sourceLabel).map(([k, v]) => ({ value: k, label: v }))} />
      </div>
    }>
      {loading ? <Spin /> : <Table dataSource={bookings} columns={columns} rowKey='id' size='small' scroll={{ x: 1100 }} pagination={{ pageSize: 20 }} />}
    </Card>
  );
}
