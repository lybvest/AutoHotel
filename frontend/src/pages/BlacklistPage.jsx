import { useState, useEffect } from 'react';
import { Card, Table, Button, Modal, Form, Input, Select, message, Tag, Popconfirm, Space } from 'antd';
import { StopOutlined, PlusOutlined, CheckOutlined } from '@ant-design/icons';
import api from '../api';
import dayjs from 'dayjs';

export default function BlacklistPage() {
  const [guests, setGuests] = useState([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingGuest, setEditingGuest] = useState(null);
  const [form] = Form.useForm();

  const loadGuests = async () => {
    setLoading(true);
    try {
      const res = await api.get('/guests', { params: { keyword: '' } });
      setGuests(res.data);
    } catch (e) {}
    setLoading(false);
  };

  useEffect(() => { loadGuests(); }, []);

  const blacklisted = guests.filter(g => g.is_blacklisted);

  const handleBlacklist = (guest) => {
    setEditingGuest(guest);
    form.setFieldsValue({ blacklist_reason: guest.blacklist_reason || '' });
    setModalOpen(true);
  };

  const handleSave = async () => {
    const values = await form.validateFields();
    try {
      await api.put('/guests/' + editingGuest.id, {
        is_blacklisted: true,
        blacklist_reason: values.blacklist_reason
      });
      message.success('已加入黑名单');
      setModalOpen(false);
      loadGuests();
    } catch (e) { message.error('操作失败'); }
  };

  const handleRemoveBlacklist = async (guest) => {
    try {
      await api.put('/guests/' + guest.id, { is_blacklisted: false, blacklist_reason: '' });
      message.success('已移出黑名单');
      loadGuests();
    } catch (e) { message.error('操作失败'); }
  };

  const columns = [
    { title: '姓名', dataIndex: 'name' },
    { title: '身份证号', dataIndex: 'id_card_number' },
    { title: '手机', dataIndex: 'phone' },
    { title: '加入时间', dataIndex: 'created_at', render: v => v ? dayjs(v).format('YYYY-MM-DD') : '-' },
    { title: '原因', dataIndex: 'blacklist_reason', render: v => v || '-' },
    { title: '操作', render: (_, r) => (
      <Popconfirm title='确定移出黑名单？' onConfirm={() => handleRemoveBlacklist(r)}>
        <Button size='small' icon={<CheckOutlined />} type='primary'>移出黑名单</Button>
      </Popconfirm>
    )},
  ];

  const allColumns = [
    { title: '姓名', dataIndex: 'name' },
    { title: '身份证号', dataIndex: 'id_card_number' },
    { title: '手机', dataIndex: 'phone' },
    { title: '黑名单', dataIndex: 'is_blacklisted', render: v => v ? <Tag color='red'>是</Tag> : <Tag>否</Tag> },
    { title: '操作', render: (_, r) => r.is_blacklisted ? null : (
      <Button size='small' danger icon={<StopOutlined />} onClick={() => handleBlacklist(r)}>加入黑名单</Button>
    )},
  ];

  return (
    <div>
      <Card title={<><StopOutlined /> 黑名单管理</>} style={{ marginBottom: 16 }}>
        <Table dataSource={blacklisted} columns={columns} rowKey='id' size='small' loading={loading} pagination={false}
          locale={{ emptyText: '黑名单为空' }}
        />
      </Card>

      <Card title='所有客人'>
        <Table dataSource={guests} columns={allColumns} rowKey='id' size='small' loading={loading} pagination={{ pageSize: 15 }} />
      </Card>

      <Modal title='加入黑名单' open={modalOpen} onOk={handleSave} onCancel={() => setModalOpen(false)}>
        <Form form={form} layout='vertical'>
          <p>将 <strong>{editingGuest?.name}</strong> ({editingGuest?.id_card_number}) 加入黑名单</p>
          <Form.Item name='blacklist_reason' label='拉黑原因' rules={[{ required: true }]}>
            <Input.TextArea rows={3} placeholder='请填写拉黑原因' />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
