import { useState, useEffect } from 'react';
import { Row, Col, Card, Table, Tag, Spin } from 'antd';
import { HomeOutlined, TeamOutlined, CheckCircleOutlined, ClearOutlined, LoginOutlined, LogoutOutlined, DollarOutlined, ToolOutlined } from '@ant-design/icons';
import ReactECharts from 'echarts-for-react';
import { getDashboardStats, getBookings } from '../api';
import api from '../api';
import dayjs from 'dayjs';

const PINE = '#2e5e4e';
const BRASS = '#b08d57';
const STEEL = '#4a7ba6';
const TEAL = '#3d7a8a';
const GRAY = '#8d9793';
const WARM_RED = '#c4554d';
const AMBER = '#d99a3d';
const GREEN = '#3d8361';
const CHART_FONT = 'Georgia, "Microsoft YaHei", serif';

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
  const occupancyRate = stats && stats.total_rooms > 0 ? Math.round((stats.occupied_rooms / stats.total_rooms) * 100) : 0;
  const gaugeOption = {
    series: [{
      type: 'gauge', startAngle: 210, endAngle: -30, center: ['50%', '60%'], radius: '90%',
      min: 0, max: 100,
      axisLine: { lineStyle: { width: 16, color: [[0.5, AMBER], [0.8, GREEN], [1, BRASS]] } },
      pointer: { length: '60%', width: 6, itemStyle: { color: PINE } },
      axisTick: { show: false },
      splitLine: { show: false },
      axisLabel: { show: false },
      detail: {
        valueAnimation: true, fontSize: 30, fontFamily: CHART_FONT,
        color: '#26302b', formatter: '{value}%', offsetCenter: [0, '50%'],
      },
      data: [{ value: occupancyRate }],
    }],
  };

  // 最近7天收入趋势
  const days = revenueTrend.days.length > 0 ? revenueTrend.days : Array.from({ length: 7 }, (_, i) => dayjs().subtract(6 - i, 'day').format('MM/DD'));
  const revenueOption = {
    tooltip: { trigger: 'axis' },
    grid: { left: 48, right: 16, top: 28, bottom: 28 },
    xAxis: { type: 'category', data: days, axisLine: { lineStyle: { color: '#d8d4c8' } }, axisLabel: { fontFamily: CHART_FONT, color: '#8a918c' } },
    yAxis: { type: 'value', name: '元', splitLine: { lineStyle: { color: '#eae6db' } }, axisLabel: { fontFamily: CHART_FONT, color: '#8a918c' } },
    series: [{
      data: revenueTrend.revenues.length > 0 ? revenueTrend.revenues : Array.from({ length: 7 }, () => 0),
      type: 'line', smooth: true,
      lineStyle: { width: 2.5, color: PINE },
      itemStyle: { color: PINE, borderColor: '#fff', borderWidth: 1 },
      symbolSize: 7,
      areaStyle: {
        color: {
          type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
          colorStops: [
            { offset: 0, color: 'rgba(46,94,78,0.28)' },
            { offset: 1, color: 'rgba(46,94,78,0.02)' },
          ],
        },
      },
    }],
  };

  // OTA 来源占比
  const sourceCount = {};
  recentBookings.forEach(b => { sourceCount[b.source] = (sourceCount[b.source] || 0) + 1; });
  const pieColors = [PINE, BRASS, STEEL, WARM_RED];
  const sourceOption = {
    tooltip: { trigger: 'item' },
    legend: { bottom: 0, itemWidth: 10, itemHeight: 10, textStyle: { color: '#6b756f', fontSize: 12 } },
    color: pieColors,
    series: [{
      type: 'pie', radius: ['42%', '68%'], center: ['50%', '44%'],
      data: [
        { value: sourceCount.walk_in || 0, name: '散客' },
        { value: sourceCount.meituan || 0, name: '美团' },
        { value: sourceCount.fliggy || 0, name: '飞猪' },
        { value: sourceCount.ctrip || 0, name: '携程' },
      ].filter(d => d.value > 0),
      label: { formatter: '{b}\n{d}%', fontFamily: CHART_FONT, color: '#5a635e' },
      itemStyle: { borderColor: '#fff', borderWidth: 2 },
    }],
  };

  const statusColor = { checked_in: 'green', checked_out: 'default', pending: 'blue', confirmed: 'cyan', cancelled: 'red', no_show: 'orange' };
  const statusLabel = { checked_in: '已入住', checked_out: '已退房', pending: '待确认', confirmed: '已确认', cancelled: '已取消', no_show: '未到' };

  const statCards = [
    { label: '总房间', value: stats?.total_rooms || 0, icon: <HomeOutlined />, chip: '#4a544f' },
    { label: '已入住', value: stats?.occupied_rooms || 0, icon: <TeamOutlined />, chip: WARM_RED },
    { label: '空闲', value: stats?.available_rooms || 0, icon: <CheckCircleOutlined />, chip: GREEN },
    { label: '脏房', value: stats?.dirty_rooms || 0, icon: <ClearOutlined />, chip: AMBER },
    { label: '维修中', value: stats?.maintenance_rooms || 0, icon: <ToolOutlined />, chip: GRAY },
    { label: '今日入住', value: stats?.today_check_ins || 0, icon: <LoginOutlined />, chip: STEEL },
    { label: '今日退房', value: stats?.today_check_outs || 0, icon: <LogoutOutlined />, chip: TEAL },
    { label: '今日收入', value: stats?.today_revenue || 0, icon: <DollarOutlined />, chip: BRASS, suffix: '元' },
  ];

  const pendingAlerts = alertStats?.pending ?? stats?.pending_alerts ?? 0;
  const criticalAlerts = alertStats?.critical_pending ?? 0;
  const todayAlerts = alertStats?.today ?? 0;

  const miniCards = [
    { label: '待处理预警', value: pendingAlerts, chip: pendingAlerts > 0 ? WARM_RED : GREEN },
    { label: '严重预警', value: criticalAlerts, chip: criticalAlerts > 0 ? WARM_RED : GREEN },
    { label: '今日预警', value: todayAlerts, chip: AMBER },
  ];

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
      <Row gutter={[16, 16]}>
        {statCards.map((c, i) => (
          <Col key={c.label} xs={12} sm={8} lg={6} xl={3}>
            <div className="stat-card" style={{ '--chip': c.chip, animationDelay: `${i * 50}ms` }}>
              <div className="stat-top">
                <div className="stat-icon">{c.icon}</div>
                <div className="stat-label">{c.label}</div>
              </div>
              <div className="stat-value">
                {c.value}
                {c.suffix && <span className="stat-suffix">{c.suffix}</span>}
              </div>
            </div>
          </Col>
        ))}
      </Row>

      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col xs={24} lg={8}>
          <Card title="入住率" size="small" className="chart-card">
            <ReactECharts option={gaugeOption} style={{ height: 210 }} />
          </Card>
        </Col>
        <Col xs={24} lg={8}>
          <Card title="近7日收入趋势" size="small" className="chart-card">
            <ReactECharts option={revenueOption} style={{ height: 210 }} />
          </Card>
        </Col>
        <Col xs={24} lg={8}>
          <Card title="订单来源分布" size="small" className="chart-card">
            <ReactECharts option={sourceOption} style={{ height: 210 }} />
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        {miniCards.map(c => (
          <Col key={c.label} xs={24} sm={8}>
            <div className="mini-card" style={{ '--chip': c.chip }}>
              <div className="mini-label"><span className="mini-dot" />{c.label}</div>
              <div className="mini-value" style={{ color: c.value > 0 ? c.chip : undefined }}>{c.value}</div>
            </div>
          </Col>
        ))}
      </Row>

      {alertStats?.by_type && alertStats.by_type.length > 0 && (
        <Card title="预警类型分布" size="small" className="chart-card" style={{ marginTop: 16 }}>
          <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
            {alertStats.by_type.map((item) => {
              const typeLabels = {
                stranger_detected: "陌生人",
                tailgating: "尾随",
                curfew_violation: "宵禁违规",
                long_stay_no_activity: "长时无活动",
                door_lock_low_battery: "门锁低电量",
                camera_offline: "摄像头离线",
                room_not_cleaned: "未清洁",
                blacklist_match: "黑名单",
                minor_alone: "未成年人",
                system_error: "系统异常",
              };
              return (
                <Tag key={item.type} color="volcano" style={{ fontSize: 13, padding: "4px 10px" }}>
                  {typeLabels[item.type] || item.type}: {item.count}
                </Tag>
              );
            })}
          </div>
        </Card>
      )}

      <Card title="最近订单" className="chart-card" style={{ marginTop: 16 }}>
        <Table dataSource={recentBookings} columns={bookingColumns} rowKey="id" size="small" pagination={{ pageSize: 10 }} />
      </Card>
    </div>
  );
}
