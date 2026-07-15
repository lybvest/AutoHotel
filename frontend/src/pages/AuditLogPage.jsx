import { useState, useEffect } from 'react';
import { Card, Table, Tag, Select, Spin } from 'antd';
import { AuditOutlined } from '@ant-design/icons';
import api from '../api';
import dayjs from 'dayjs';

const actionLabels = {
  check_in: '入住', check_out: '退房', create_booking: '创建订单',
  clean_start: '开始清洁', clean_complete: '清洁完成', stranger_detected: '陌生人检测'
};

export default function AuditLogPage() {
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [actionFilter, setActionFilter] = useState(null);

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const res = await api.get('/audit/logs', { params: { action: actionFilter, limit: 200 } });
        setLogs(res.data);
      } catch (e) {}
      setLoading(false);
    };
    load();
  }, [actionFilter]);

  const columns = [
    { title: '时间', dataIndex: 'created_at', key: 'time', width: 160, render: v => dayjs(v).format('MM-DD HH:mm:ss') },
    { title: '操作人', dataIndex: 'operator', key: 'operator', width: 100 },
    { title: '操作', dataIndex: 'action', key: 'action', width: 100, render: v => <Tag>{actionLabels[v] || v}</Tag> },
    { title: '对象', key: 'entity', render: (_, r) => `${r.entity_type || ''} #${r.entity_id?.slice(-8) || ''}` },
    { title: '详情', dataIndex: 'detail', key: 'detail', render: v => {
      try { return JSON.stringify(JSON.parse(v), null, 0).slice(0, 100); } catch { return v?.slice(0, 100) || '-'; }
    }},
  ];

  return (
    <Card title={<><AuditOutlined /> 操作审计日志</>} extra={
      <Select placeholder="操作筛选" allowClear style={{ width: 140 }} onChange={setActionFilter}
        options={Object.entries(actionLabels).map(([k, v]) => ({ value: k, label: v }))} />
    }>
      {loading ? <Spin /> : <Table dataSource={logs} columns={columns} rowKey="id" size="small" pagination={{ pageSize: 30 }} />}
    </Card>
  );
}
