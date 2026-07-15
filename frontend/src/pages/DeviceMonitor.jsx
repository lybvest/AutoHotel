import { useState, useEffect } from 'react';
import { Card, Table, Tag, Spin, Badge, Row, Col, Statistic } from 'antd';
import { VideoCameraOutlined, LockOutlined, WifiOutlined } from '@ant-design/icons';
import api from '../api';

export default function DeviceMonitor() {
  const [rooms, setRooms] = useState([]);
  const [cameras, setCameras] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const load = async () => {
      try {
        const [roomsRes, camerasRes] = await Promise.all([
          api.get('/rooms'),
          api.get('/surveillance/cameras')
        ]);
        setRooms(roomsRes.data);
        setCameras(camerasRes.data);
      } catch (e) {}
      setLoading(false);
    };
    load();
    const interval = setInterval(load, 30000);
    return () => clearInterval(interval);
  }, []);

  if (loading) return <Spin size='large' style={{ display: 'block', margin: '100px auto' }} />;

  const lockColumns = [
    { title: '房间', dataIndex: 'room_number', width: 80 },
    { title: '楼层', dataIndex: 'floor', render: v => v + 'F' },
    { title: '设备ID', dataIndex: 'lock_device_id', render: v => v || <Tag color='default'>未绑定</Tag> },
    { title: '当前密码', dataIndex: 'lock_password', render: v => v || '-' },
    { title: '密码有效期', dataIndex: 'lock_password_expire', render: v => v || '-' },
    { title: '状态', key: 'status', render: (_, r) => {
      if (!r.lock_device_id) return <Tag>未配置</Tag>;
      const expired = r.lock_password_expire && new Date(r.lock_password_expire) < new Date();
      return <Badge status={expired ? 'default' : 'processing'} text={expired ? '密码已过期' : '运行中'} />;
    }},
  ];

  const cameraColumns = [
    { title: '编号', dataIndex: 'camera_id', width: 100 },
    { title: '位置', dataIndex: 'location', render: v => v || '-' },
    { title: '类型', dataIndex: 'camera_type', render: v => v || '-' },
    { title: '状态', key: 'status', render: () => <Badge status='processing' text='在线' /> },
    { title: '分辨率', dataIndex: 'resolution', render: v => v || '-' },
  ];

  return (
    <div>
      <Row gutter={16} style={{ marginBottom: 16 }}>
        <Col span={6}><Card><Statistic title='门锁设备' value={rooms.filter(r => r.lock_device_id).length} suffix={'/' + rooms.length} prefix={<LockOutlined />} /></Card></Col>
        <Col span={6}><Card><Statistic title='摄像头' value={cameras.length} prefix={<VideoCameraOutlined />} /></Card></Col>
        <Col span={6}><Card><Statistic title='有效密码' value={rooms.filter(r => r.lock_password && r.lock_password_expire && new Date(r.lock_password_expire) > new Date()).length} prefix={<WifiOutlined />} /></Card></Col>
        <Col span={6}><Card><Statistic title='在线设备' value={cameras.length + rooms.filter(r => r.lock_device_id).length} suffix='台' /></Card></Col>
      </Row>

      <Card title={<><LockOutlined /> 门锁状态</>} style={{ marginBottom: 16 }}>
        <Table dataSource={rooms} columns={lockColumns} rowKey='id' size='small' pagination={false} />
      </Card>

      <Card title={<><VideoCameraOutlined /> 摄像头状态</>}>
        <Table dataSource={cameras} columns={cameraColumns} rowKey='camera_id' size='small' pagination={false}
          locale={{ emptyText: '暂无摄像头配置' }}
        />
      </Card>
    </div>
  );
}
