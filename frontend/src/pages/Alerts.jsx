import { useState, useEffect } from 'react';
import { Card, Table, Tag, Button, message, Spin, Select, Space } from 'antd';
import { CheckOutlined, ReloadOutlined } from '@ant-design/icons';
import { getAlerts, resolveAlert } from '../api';
import dayjs from 'dayjs';

const severityColor = { info: 'blue', warning: 'orange', critical: 'red' };
const severityLabel = { info: '信息', warning: '警告', critical: '严重' };
const alertTypeLabel = {
  stranger_detected: '陌生人检测', tailgating: '尾随检测', curfew_violation: '宵禁违规',
  long_stay_no_activity: '长时间无活动', door_lock_low_battery: '门锁低电量',
  camera_offline: '摄像头离线', room_not_cleaned: '房间未打扫', blacklist_match: '黑名单匹配',
  minor_alone: '未成年人单独入住', system_error: '系统错误'
};

export default function Alerts() {
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [resolvedFilter, setResolvedFilter] = useState(false);

  const loadAlerts = async () => {
    setLoading(true);
    try {
      const res = await getAlerts(resolvedFilter === null ? undefined : resolvedFilter);
      setAlerts(res.data);
    } catch (e) {}
    setLoading(false);
  };

  useEffect(() => { loadAlerts(); const t = setInterval(loadAlerts, 30000); return () => clearInterval(t); }, [resolvedFilter]);

  const handleResolve = async (id) => {
    try {
      await resolveAlert(id);
      message.success('预警已处理');
      setAlerts(alerts.map(a => a.id === id ? { ...a, is_resolved: true } : a));
    } catch (e) { message.error('操作失败'); }
  };

  const columns = [
    { title: '类型', dataIndex: 'alert_type', key: 'type', render: v => alertTypeLabel[v] || v },
    { title: '严重程度', dataIndex: 'severity', key: 'severity', render: v => <Tag color={severityColor[v]}>{severityLabel[v]}</Tag> },
    { title: '标题', dataIndex: 'title', key: 'title' },
    { title: '消息', dataIndex: 'message', key: 'message', render: v => v || '-' },
    { title: '时间', dataIndex: 'created_at', key: 'created', render: v => dayjs(v).format('MM-DD HH:mm:ss') },
    { title: '状态', dataIndex: 'is_resolved', key: 'resolved', render: v => v ? <Tag color='green'>已处理</Tag> : <Tag color='red'>未处理</Tag> },
    { title: '操作', key: 'action', render: (_, r) => !r.is_resolved && (
      <Button type='link' icon={<CheckOutlined />} onClick={() => handleResolve(r.id)}>标记已处理</Button>
    )},
  ];

  return (
    <Card title='预警中心' extra={
      <Space>
        <Select value={resolvedFilter} onChange={setResolvedFilter} style={{ width: 120 }}
          options={[{ value: false, label: '未处理' }, { value: true, label: '已处理' }, { value: null, label: '全部' }]} />
        <Button icon={<ReloadOutlined />} onClick={loadAlerts}>刷新</Button>
      </Space>
    }>
      {loading ? <Spin /> : <Table dataSource={alerts} columns={columns} rowKey='id' size='small' pagination={{ pageSize: 20 }}
        locale={{ emptyText: '暂无预警' }} />}
    </Card>
  );
}
