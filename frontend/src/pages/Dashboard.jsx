import { useState, useEffect } from 'react';
import { Row, Col, Card, Statistic, Table, Tag, Spin } from 'antd';
import { HomeOutlined, TeamOutlined, DollarOutlined, AlertOutlined, LoginOutlined, LogoutOutlined } from '@ant-design/icons';
import ReactECharts from 'echarts-for-react';
import { getDashboardStats, getBookings } from '../api';
import api from '../api';
import dayjs from 'dayjs';

export default function Dashboard() {
  const [stats, setStats] = useState(null);
  const [recentBookings, setRecentBookings] = useState([]);
  const [revenueTrend, setRevenueTrend] = useState({ days: [], revenues: [] });
  const [alertStats, setAlertStats] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const load = async () => {
      try {
        const [statsRes, bookingsRes] = await Promise.all([
          getDashboardStats(), getBookings({ limit: 100 })
        ]);
        setStats(statsRes.data);
        setRecentBookings(bookingsRes.data);
        try { const trendRes = await api.get("/dashboard/revenue-trend"); setRevenueTrend(trendRes.data); } catch(e) {}
        try { const alertRes = await api.get("/alerts/stats"); setAlertStats(alertRes.data); } catch(e) {}
      } catch (e) { console.error(e); }
      setLoading(false);
    };
    load();
  }, []);

  if (loading) return <Spin size="large" style={{ display: 'block', margin: '100px auto' }} />;

  // 入住率仪表盘
  const occupancyRate = stats ? Math.round((stats.occupied_rooms / stats.total_rooms) * 100) : 0;
  const gaugeOption = {
    series: [{
      type: 'gauge', startAngle: 210, endAngle: -30, center: ['50%', '60%'], radius: '90%',
      min: 0, max: 100,
      axisLine: { lineStyle: { width: 16, color: [[0.3, '#52c41a'], [0.7, '#faad14'], [1, '#f5222d']] } },
      pointer: { length: '60%', width: 6 },
      axisTick: { show: false },
      splitLine: { show: false },
      axisLabel: { show: false },
      detail: { valueAnimation: true, fontSize: 28, formatter: '{value}%', offsetCenter: [0, '50%'] },
      data: [{ value: occupancyRate }],
    }],
  };

  // 最近7天收入趋势（模拟）
  const days = revenueTrend.days.length > 0 ? revenueTrend.days : Array.from({ length: 7 }, (_, i) => dayjs().subtract(6 - i, 'day').format('MM/DD'));
  const revenueOption = {
    tooltip: { trigger: 'axis' },
    xAxis: { type: 'category', data: days },
    yAxis: { type: 'value', name: '元' },
    series: [{
      data: revenueTrend.revenues.length > 0 ? revenueTrend.revenues : Array.from({ length: 7 }, () => 0),
      type: 'line', smooth: true, areaStyle: { opacity: 0.3 },
      itemStyle: { color: '#1890ff' },
    }],
  };

  // OTA 来源占比
  const sourceCount = {};
  recentBookings.forEach(b => { sourceCount[b.source] = (sourceCount[b.source] || 0) + 1; });
  const sourceOption = {
    tooltip: { trigger: 'item' },
    legend: { bottom: 0 },
    series: [{
      type: 'pie', radius: ['40%', '70%'], center: ['50%', '45%'],
      data: [
        { value: sourceCount.walk_in || 0, name: '散客' },
        { value: sourceCount.meituan || 0, name: '美团' },
        { value: sourceCount.fliggy || 0, name: '飞猪' },
        { value: sourceCount.ctrip || 0, name: '携程' },
      ].filter(d => d.value > 0),
      label: { formatter: '{b}\n{d}%' },
    }],
  };

  const statusColor = { checked_in: 'green', checked_out: 'default', pending: 'blue', confirmed: 'cyan', cancelled: 'red', no_show: 'orange' };
  const statusLabel = { checked_in: '已入住', checked_out: '已退房', pending: '待确认', confirmed: '已确认', cancelled: '已取消', no_show: '未到' };

  const bookingColumns = [
    { title: '订单号', dataIndex: 'booking_no', key: 'booking_no', width: 160 },
    { title: '客人', key: 'guest', render: (_, r) => r.guest?.name || '-' },
    { title: '房间', key: 'room', render: (_, r) => r.room?.room_number || '-' },
    { title: '来源', dataIndex: 'source', key: 'source', render: v => ({ walk_in: '散客', meituan: '美团', fliggy: '飞猪', ctrip: '携程' }[v] || v) },
    { title: '状态', dataIndex: 'status', key: 'status', render: v => <Tag color={statusColor[v]}>{statusLabel[v] || v}</Tag> },
    { title: '入住', key: 'check_in', render: (_, r) => r.check_in_time ? dayjs(r.check_in_time).format('MM-DD HH:mm') : '-' },
    { title: '金额', key: 'price', render: (_, r) => `¥${r.total_price || r.room_price || 0}` },
  ];

  return (
    <div>
      <Row gutter={16} style={{ marginBottom: 24 }}>
        <Col span={4}><Card><Statistic title="总房间" value={stats?.total_rooms || 0} prefix={<HomeOutlined />} /></Card></Col>
        <Col span={4}><Card><Statistic title="已入住" value={stats?.occupied_rooms || 0} valueStyle={{ color: '#3f8600' }} prefix={<TeamOutlined />} /></Card></Col>
        <Col span={4}><Card><Statistic title="空闲" value={stats?.available_rooms || 0} valueStyle={{ color: '#1890ff' }} /></Card></Col>
        <Col span={4}><Card><Statistic title="脏房" value={stats?.dirty_rooms || 0} valueStyle={{ color: '#faad14' }} /></Card></Col>
        <Col span={4}><Card><Statistic title="今日入住" value={stats?.today_check_ins || 0} prefix={<LoginOutlined />} /></Card></Col>
        <Col span={4}><Card><Statistic title="今日收入" value={stats?.today_revenue || 0} precision={0} prefix={<DollarOutlined />} suffix="元" /></Card></Col>
      </Row>

      <Row gutter={16} style={{ marginBottom: 24 }}>
        <Col span={8}>
          <Card title="入住率" size="small">
            <ReactECharts option={gaugeOption} style={{ height: 200 }} />
          </Card>
        </Col>
        <Col span={8}>
          <Card title="近7日收入趋势" size="small">
            <ReactECharts option={revenueOption} style={{ height: 200 }} />
          </Card>
        </Col>
        <Col span={8}>
          <Card title="订单来源分布" size="small">
            <ReactECharts option={sourceOption} style={{ height: 200 }} />
          </Card>
        </Col>
      </Row>

      <Row gutter={16}>
        <Col span={6}>
          <Card title={<><AlertOutlined /> 待处理预警</>} size="small">
            <Statistic value={alertStats?.pending || stats?.pending_alerts || 0}
              valueStyle={{ color: (alertStats?.pending || 0) > 0 ? "#cf1322" : "#3f8600" }} />
          </Card>
        </Col>
        <Col span={6}>
          <Card title={<><AlertOutlined /> 严重预警</>} size="small">
            <Statistic value={alertStats?.critical_pending || 0}
              valueStyle={{ color: (alertStats?.critical_pending || 0) > 0 ? "#cf1322" : "#3f8600" }} />
          </Card>
        </Col>
        <Col span={6}>
          <Card title={<><AlertOutlined /> 严重预警</>} size="small">
            <Statistic value={alertStats?.today || 0} />
          </Card>
        </Col>
        <Col span={6}>
          <Card title={<><LogoutOutlined /> 今日退房</>} size="small">
            <Statistic value={stats?.today_check_outs || 0} />
          </Card>
        </Col>
      </Row>

      {alertStats?.by_type && alertStats.by_type.length > 0 && (
        <Row gutter={16} style={{ marginTop: 16 }}>
          <Col span={24}>
            <Card title="预警类型分布" size="small">
              <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
                {alertStats.by_type.map((item) => {
                  const typeLabels = {
                    stranger_detected: "无活动", tailgating: "??", curfew_violation: "??",
                    long_stay_no_activity: "无活动", door_lock_low_battery: "门锁低电",
                    camera_offline: "无活动", room_not_cleaned: "无活动", blacklist_match: "无活动",
                    minor_alone: "无活动", system_error: "门锁低电"
                  };
                  return (
                    <Tag key={item.type} color="volcano" style={{ fontSize: 13, padding: "4px 8px" }}>
                      {typeLabels[item.type] || item.type}: {item.count}
                    </Tag>
                  );
                })}
              </div>
            </Card>
          </Col>
        </Row>
      )}

      <Card title="最近订单" style={{ marginTop: 24 }}>
        <Table dataSource={recentBookings} columns={bookingColumns} rowKey="id" size="small" pagination={{ pageSize: 10 }} />
      </Card>
    </div>
  );
}
