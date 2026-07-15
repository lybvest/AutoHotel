import { useState, useEffect } from 'react';
import { Card, Table, Statistic, Row, Col, DatePicker, Spin, Button } from 'antd';
import { DollarOutlined, DownloadOutlined } from '@ant-design/icons';
import api from '../api';
import dayjs from 'dayjs';

export default function ReportsPage() {
  const [bookings, setBookings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [dateRange, setDateRange] = useState([dayjs().startOf('day'), dayjs().endOf('day')]);

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const res = await api.get('/bookings', { params: { limit: 500 } });
        setBookings(res.data);
      } catch (e) {}
      setLoading(false);
    };
    load();
  }, []);

  const filtered = bookings.filter(b => {
    if (!b.check_in_time) return false;
    const d = dayjs(b.check_in_time);
    return d.isAfter(dateRange[0].subtract(1, 'day')) && d.isBefore(dateRange[1].add(1, 'day'));
  });

  const totalRevenue = filtered.reduce((sum, b) => sum + (b.total_price || 0), 0);
  const checkInCount = filtered.filter(b => b.status === 'checked_in').length;
  const checkOutCount = filtered.filter(b => b.status === 'checked_out').length;

  const sourceRevenue = {};
  filtered.forEach(b => { sourceRevenue[b.source] = (sourceRevenue[b.source] || 0) + (b.total_price || 0); });

  const columns = [
    { title: '订单号', dataIndex: 'booking_no', width: 150 },
    { title: '客人', render: (_, r) => r.guest?.name || '-' },
    { title: '房间', render: (_, r) => r.room?.room_number || '-' },
    { title: '来源', dataIndex: 'source', render: v => ({ walk_in: '散客', meituan: '美团', fliggy: '飞猪', ctrip: '携程' }[v] || v) },
    { title: '状态', dataIndex: 'status', render: v => ({ checked_in: '已入住', checked_out: '已退房', pending: '待确认', confirmed: '已确认', cancelled: '已取消', no_show: '未到' }[v] || v) },
    { title: '入住', render: (_, r) => r.check_in_time ? dayjs(r.check_in_time).format('MM-DD HH:mm') : '-' },
    { title: '金额', render: (_, r) => `¥${r.total_price || 0}` },
  ];

  const handleExport = () => {
    window.open('/api/export/bookings', '_blank');
  };

  return (
    <div>
      <Row gutter={16} style={{ marginBottom: 24 }}>
        <Col span={5}><Card><Statistic title="营业收入" value={totalRevenue} prefix={<DollarOutlined />} precision={0} suffix="元" /></Card></Col>
        <Col span={5}><Card><Statistic title="入住数" value={checkInCount} /></Card></Col>
        <Col span={5}><Card><Statistic title="退房数" value={checkOutCount} /></Card></Col>
        <Col span={5}><Card><Statistic title="总订单" value={filtered.length} /></Card></Col>
        <Col span={4}><Card><Button type="primary" icon={<DownloadOutlined />} onClick={handleExport} block>导出Excel</Button></Card></Col>
      </Row>
      <Card title="订单明细" extra={<DatePicker.RangePicker value={dateRange} onChange={v => v && setDateRange(v)} />}>
        {loading ? <Spin /> : <Table dataSource={filtered} columns={columns} rowKey="id" size="small" pagination={{ pageSize: 20 }} scroll={{ x: 900 }} />}
      </Card>
    </div>
  );
}
