import { useState, useEffect } from 'react';
import { Card, Table, Button, Tag, message, Spin, Select, Input, Row, Col, Statistic, Space } from 'antd';
import { ClearOutlined, PlayCircleOutlined, CheckCircleOutlined, ReloadOutlined, FilterOutlined } from '@ant-design/icons';
import { getCleaningTasks, startCleaning, completeCleaning } from '../api';
import api from '../api';
import dayjs from 'dayjs';

const statusColor = { pending: 'orange', in_progress: 'blue', completed: 'green', verified: 'purple' };
const statusLabel = { pending: '待打扫', in_progress: '打扫中', completed: '已完成', verified: '已验收' };

const CLEANER_OPTIONS = ['张阿姨', '李阿姨', '王阿姨', '赵阿姨', '陈阿姨', '刘阿姨', '清洁员A', '清洁员B'];

export default function Cleaning() {
  const [tasks, setTasks] = useState([]);
  const [loading, setLoading] = useState(true);
  const [cleanerName, setCleanerName] = useState('');
  const [floorFilter, setFloorFilter] = useState(null);
  const [statusFilter, setStatusFilter] = useState(null);
  const [rooms, setRooms] = useState([]);

  const loadTasks = async () => {
    setLoading(true);
    try {
      const [tasksRes, roomsRes] = await Promise.all([
        getCleaningTasks(false),
        api.get('/rooms')
      ]);
      setTasks(tasksRes.data);
      setRooms(roomsRes.data);
    } catch (e) {}
    setLoading(false);
  };

  useEffect(() => { loadTasks(); const t = setInterval(loadTasks, 30000); return () => clearInterval(t); }, []);

  const handleStart = async (taskId) => {
    if (!cleanerName) { message.warning('请选择清洁员'); return; }
    try { await startCleaning(taskId, cleanerName); message.success('已开始清洁'); loadTasks(); } catch (e) {}
  };

  const handleComplete = async (taskId) => {
    try { await completeCleaning(taskId, { cleaner_name: cleanerName || '清洁员', remark: '' }); message.success('清洁完成'); loadTasks(); } catch (e) {}
  };

  const filteredTasks = tasks.filter(t => {
    const roomNumber = t.room?.room_number || '';
    const floor = roomNumber ? parseInt(roomNumber[0]) : null;
    if (floorFilter && floor !== floorFilter) return false;
    if (statusFilter && t.status !== statusFilter) return false;
    return true;
  });

  const pendingCount = tasks.filter(t => t.status === 'pending').length;
  const inProgressCount = tasks.filter(t => t.status === 'in_progress').length;
  const completedToday = tasks.filter(t => t.status === 'completed' && t.completed_at && dayjs(t.completed_at).isSame(dayjs(), 'day')).length;
  const floors = [...new Set(rooms.map(r => r.floor))].sort();

  const columns = [
    { title: '房间', key: 'room', render: (_, r) => r.room?.room_number || '-' },
    { title: '房型', key: 'type', render: (_, r) => r.room?.room_type?.name || '-' },
    { title: '楼层', key: 'floor', render: (_, r) => r.room?.floor ? r.room.floor + 'F' : '-' },
    { title: '清洁员', dataIndex: 'assigned_to', key: 'cleaner', render: v => v || <Tag color='default'>未分配</Tag> },
    { title: '状态', dataIndex: 'status', key: 'status', render: v => <Tag color={statusColor[v]}>{statusLabel[v]}</Tag> },
    { title: '创建时间', dataIndex: 'created_at', key: 'created', render: v => dayjs(v).format('MM-DD HH:mm') },
    { title: '完成时间', dataIndex: 'completed_at', key: 'completed', render: v => v ? dayjs(v).format('MM-DD HH:mm') : '-' },
    { title: '备注', dataIndex: 'remark', key: 'remark', render: v => v || '-' },
    { title: '操作', key: 'action', render: (_, r) => (
      <Space size={4}>
        {r.status === 'pending' && <Button size='small' icon={<PlayCircleOutlined />} onClick={() => handleStart(r.id)}>开始</Button>}
        {r.status === 'in_progress' && <Button size='small' icon={<CheckCircleOutlined />} onClick={() => handleComplete(r.id)} style={{ background: '#52c41a', borderColor: '#52c41a', color: '#fff' }}>完成</Button>}
      </Space>
    )},
  ];

  return (
    <div>
      <Row gutter={16} style={{ marginBottom: 16 }}>
        <Col span={6}><Card size='small'><Statistic title='待打扫' value={pendingCount} valueStyle={{ color: '#faad14' }} /></Card></Col>
        <Col span={6}><Card size='small'><Statistic title='打扫中' value={inProgressCount} valueStyle={{ color: '#1890ff' }} /></Card></Col>
        <Col span={6}><Card size='small'><Statistic title='今日完成' value={completedToday} valueStyle={{ color: '#52c41a' }} /></Card></Col>
        <Col span={6}><Card size='small'><Statistic title='总计' value={tasks.length} /></Card></Col>
      </Row>

      <Card title={<><ClearOutlined /> 清洁调度</>} extra={
        <Space>
          <Select placeholder='楼层' allowClear style={{ width: 100 }} onChange={setFloorFilter}
            options={floors.map(f => ({ value: f, label: f + '楼' }))} />
          <Select placeholder='状态' allowClear style={{ width: 110 }} onChange={setStatusFilter}
            options={Object.entries(statusLabel).map(([k, v]) => ({ value: k, label: v }))} />
          <Select placeholder='选择清洁员' style={{ width: 130 }} value={cleanerName || undefined} onChange={setCleanerName} allowClear
            options={CLEANER_OPTIONS.map(n => ({ value: n, label: n }))} />
          <Button icon={<ReloadOutlined />} onClick={loadTasks}>刷新</Button>
        </Space>
      }>
        {loading ? <Spin /> : <Table dataSource={filteredTasks} columns={columns} rowKey='id' size='small' pagination={{ pageSize: 20 }}
          locale={{ emptyText: '暂无清洁任务，退房或手动标记脏房后自动生成' }} />}
      </Card>
    </div>
  );
}
