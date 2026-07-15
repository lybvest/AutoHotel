import { useState, useEffect, useMemo, useRef } from 'react';
import { Card, Spin, Tag, Tooltip, Button, DatePicker, Space } from 'antd';
import { CalendarOutlined, LeftOutlined, RightOutlined } from '@ant-design/icons';
import api from '../api';
import dayjs from 'dayjs';

const stateColors = {
  available: '#52c41a', booked: '#1890ff', occupied: '#f5222d',
  dirty: '#faad14', maintenance: '#bfbfbf'
};
const stateLabels = {
  available: '空', booked: '订', occupied: '住', dirty: '脏', maintenance: '修'
};

export default function CalendarPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [weekOffset, setWeekOffset] = useState(0);
  const cacheRef = useRef({});

  const startDate = dayjs().add(weekOffset * 7, 'day').startOf('week').add(1, 'day');
  const endDate = startDate.add(13, 'day');
  const cacheKey = startDate.format("YYYY-MM-DD") + "_" + endDate.format("YYYY-MM-DD");

  useEffect(() => {
    const load = async () => {
      if (cacheRef.current[cacheKey]) { setData(cacheRef.current[cacheKey]); setLoading(false); return; }
      setLoading(true);
      try {
        const res = await api.get('/calendar/room-status', {
          params: { start_date: startDate.format('YYYY-MM-DD'), end_date: endDate.format('YYYY-MM-DD') }
        });
        setData(res.data);
        cacheRef.current[cacheKey] = res.data;
      } catch (e) { console.error(e); }
      setLoading(false);
    };
    load();
  }, [weekOffset]);

  const dateRange = useMemo(() => {
    if (!data?.dates) return [];
    return data.dates;
  }, [data]);

  if (loading) return <Spin size="large" style={{ display: 'block', margin: '100px auto' }} />;

  return (
    <div>
      <Card title={<><CalendarOutlined /> 房态日历</>} extra={
        <Space>
          <Button icon={<LeftOutlined />} onClick={() => setWeekOffset(w => w - 1)}>上一周</Button>
          <span style={{ fontWeight: 'bold' }}>
            {startDate.format('MM/DD')} - {endDate.format('MM/DD')}
          </span>
          <Button icon={<RightOutlined />} onClick={() => setWeekOffset(w => w + 1)}>下一周</Button>
          <Button onClick={() => setWeekOffset(0)}>今天</Button>
        </Space>
      }>
        <div style={{ display: 'flex', gap: 4, marginBottom: 8, flexWrap: 'wrap' }}>
          {Object.entries(stateLabels).map(([k, v]) => (
            <Tag key={k} color={stateColors[k]}>{v}={k === 'available' ? '空闲' : k === 'booked' ? '已预订' : k === 'occupied' ? '已入住' : k === 'dirty' ? '脏房' : '维修'}</Tag>
          ))}
        </div>

        <div style={{ overflow: 'auto' }}>
          <table style={{ borderCollapse: 'collapse', width: '100%', fontSize: 12 }}>
            <thead>
              <tr>
                <th style={{ position: 'sticky', left: 0, background: '#fafafa', zIndex: 2, padding: '4px 8px', border: '1px solid #f0f0f0', minWidth: 60 }}>房间</th>
                {dateRange.map(d => {
                  const day = dayjs(d);
                  const isWeekend = day.day() === 0 || day.day() === 6;
                  return (
                    <th key={d} style={{
                      padding: '4px 2px', border: '1px solid #f0f0f0', minWidth: 36, textAlign: 'center',
                      background: isWeekend ? '#fff7e6' : day.isSame(dayjs(), 'day') ? '#e6f7ff' : '#fafafa',
                      fontWeight: day.isSame(dayjs(), 'day') ? 'bold' : 'normal',
                    }}>
                      <div>{day.format('DD')}</div>
                      <div style={{ fontSize: 10, color: '#888' }}>{['日','一','二','三','四','五','六'][day.day()]}</div>
                    </th>
                  );
                })}
              </tr>
            </thead>
            <tbody>
              {data?.rooms?.map(room => (
                <tr key={room.room_id}>
                  <td style={{
                    position: 'sticky', left: 0, background: '#fff', zIndex: 1,
                    padding: '4px 8px', border: '1px solid #f0f0f0', fontWeight: 'bold',
                    whiteSpace: 'nowrap'
                  }}>
                    {room.room_number}
                    <span style={{ fontSize: 10, color: '#888', marginLeft: 4 }}>{room.floor}F</span>
                  </td>
                  {dateRange.map(d => {
                    const state = room.dates[d] || 'available';
                    return (
                      <td key={d} style={{
                        padding: 0, border: '1px solid #f0f0f0', textAlign: 'center',
                        background: stateColors[state] + '20',
                      }}>
                        <Tooltip title={`${room.room_number} - ${stateLabels[state]}`}>
                          <div style={{
                            width: '100%', height: 28, display: 'flex', alignItems: 'center', justifyContent: 'center',
                            background: stateColors[state], color: '#fff', fontSize: 10,
                            borderRadius: 2, margin: 1, cursor: 'pointer',
                          }}>
                            {stateLabels[state]}
                          </div>
                        </Tooltip>
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
