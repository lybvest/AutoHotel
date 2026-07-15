import { useState } from 'react';
import { Card, Input, Button, Descriptions, Table, Tag, Spin, message, Statistic, Row, Col } from 'antd';
import { SearchOutlined, HistoryOutlined, PrinterOutlined } from '@ant-design/icons';
import api from '../api';
import dayjs from 'dayjs';

export default function GuestHistoryPage() {
  const [guest, setGuest] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(false);
  const [idCard, setIdCard] = useState('');

  const handleSearch = async () => {
    if (!idCard) return;
    setLoading(true);
    try {
      const g = await api.get(`/guests/id-card/${idCard}`);
      setGuest(g.data);
      const b = await api.get('/bookings', { params: { limit: 100 } });
      const guestBookings = b.data.filter(bk => bk.guest?.id_card_number === idCard);
      setHistory(guestBookings);
    } catch (e) {
      setGuest(null);
      setHistory([]);
      message.warning('未找到客人记录');
    }
    setLoading(false);
  };

  const totalSpent = history.reduce((s, b) => s + (b.total_price || 0), 0);
  const totalStays = history.filter(b => b.status === 'checked_out').length;
  const roomsVisited = [...new Set(history.map(b => b.room?.room_number).filter(Boolean))];
  const lastStay = history.length > 0 ? history[0] : null;

  const columns = [
    { title: '订单号', dataIndex: 'booking_no', width: 150 },
    { title: '房间', render: (_, r) => r.room?.room_number || '-' },
    { title: '来源', dataIndex: 'source', render: v => ({ walk_in: '散客', meituan: '美团', fliggy: '飞猪', ctrip: '携程' }[v] || v) },
    { title: '状态', dataIndex: 'status', render: v => <Tag color={v === 'checked_out' ? 'default' : v === 'checked_in' ? 'green' : 'blue'}>{v}</Tag> },
    { title: '入住', render: (_, r) => r.check_in_time ? dayjs(r.check_in_time).format('MM-DD HH:mm') : '-' },
    { title: '退房', render: (_, r) => r.check_out_time ? dayjs(r.check_out_time).format('MM-DD HH:mm') : '-' },
    { title: '金额', render: (_, r) => `¥${r.total_price || 0}` },
  ];

  const handlePrint = () => {
    const w = window.open('', '_blank', 'width=400,height=600');
    const content = `
      <html><head><title>入住单</title><style>
        body { font-family: sans-serif; padding: 20px; font-size: 12px; }
        h2 { text-align: center; }
        .line { border-bottom: 1px dashed #000; margin: 8px 0; }
        .label { color: #666; }
      </style></head><body>
        <h2>🏨 AutoHotel 入住确认单</h2>
        <div class="line"></div>
        <p><span class="label">客人:</span> ${guest?.name || ''}</p>
        <p><span class="label">房间:</span> ${lastStay?.room?.room_number || ''}</p>
        <p><span class="label">入住:</span> ${lastStay?.check_in_time ? dayjs(lastStay.check_in_time).format('MM-DD HH:mm') : ''}</p>
        <p><span class="label">退房:</span> ${lastStay?.expected_check_out ? dayjs(lastStay.expected_check_out).format('MM-DD HH:mm') : ''}</p>
        <p><span class="label">WiFi:</span> AutoHotel-Free</p>
        <p><span class="label">密码:</span> 88888888</p>
        <div class="line"></div>
        <p style="text-align:center;color:#999;">感谢您的入住</p>
      </body></html>
    `;
    w.document.write(content);
    w.document.close();
    setTimeout(() => w.print(), 500);
  };

  return (
    <div>
      <Card title={<><HistoryOutlined /> 客人历史画像</>}>
        <div style={{ display: 'flex', gap: 12, marginBottom: 16 }}>
          <Input placeholder="输入身份证号" value={idCard} onChange={e => setIdCard(e.target.value)}
            onPressEnter={handleSearch} style={{ width: 280 }} prefix={<SearchOutlined />} />
          <Button type="primary" onClick={handleSearch} loading={loading}>查询</Button>
          {guest && <Button icon={<PrinterOutlined />} onClick={handlePrint}>打印入住单</Button>}
        </div>

        {loading && <Spin />}

        {guest && (
          <>
            <Card size="small" style={{ marginBottom: 16, background: '#f6ffed' }}>
              <Descriptions size="small" column={4}>
                <Descriptions.Item label="姓名">{guest.name}</Descriptions.Item>
                <Descriptions.Item label="身份证">{guest.id_card_number}</Descriptions.Item>
                <Descriptions.Item label="手机">{guest.phone || '-'}</Descriptions.Item>
                <Descriptions.Item label="首次入住">{dayjs(guest.created_at).format('YYYY-MM-DD')}</Descriptions.Item>
              </Descriptions>
              {guest.is_blacklisted && <Tag color="red">黑名单: {guest.blacklist_reason}</Tag>}
            </Card>

            <Row gutter={16} style={{ marginBottom: 16 }}>
              <Col span={6}><Card size="small"><Statistic title="累计消费" value={totalSpent} prefix="¥" precision={0} /></Card></Col>
              <Col span={6}><Card size="small"><Statistic title="入住次数" value={totalStays} suffix="次" /></Card></Col>
              <Col span={6}><Card size="small"><Statistic title="住过房间" value={roomsVisited.length} suffix="间" /></Card></Col>
              <Col span={6}><Card size="small"><Statistic title="最近入住" value={lastStay?.room?.room_number || '-'} /></Card></Col>
            </Row>
          </>
        )}

        {history.length > 0 && (
          <Card title="历史入住记录" size="small">
            <Table dataSource={history} columns={columns} rowKey="id" size="small" pagination={{ pageSize: 10 }} />
          </Card>
        )}
      </Card>
    </div>
  );
}
