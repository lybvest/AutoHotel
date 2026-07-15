import { useState, useEffect } from 'react';
import { Card, Table, Button, Modal, Form, Input, InputNumber, Select, Switch, message, Popconfirm, Tag, Space } from 'antd';
import { PlusOutlined, DollarOutlined } from '@ant-design/icons';
import api from '../api';

const ruleTypeLabels = {
  weekday: '平日价', weekend: '周末价', holiday: '节假日',
  long_stay: '连住折扣', early_bird: '早鸟优惠'
};

export default function PriceRulesPage() {
  const [rules, setRules] = useState([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingRule, setEditingRule] = useState(null);
  const [form] = Form.useForm();

  const loadRules = async () => {
    setLoading(true);
    try {
      const res = await api.get('/operations/price-rules');
      setRules(res.data);
    } catch (e) { console.error(e); }
    setLoading(false);
  };

  useEffect(() => { loadRules(); }, []);

  const handleSave = async () => {
    const values = await form.validateFields();
    try {
      if (editingRule) {
        await api.put('/operations/price-rules/' + editingRule.id, values);
        message.success('策略已更新');
      } else {
        await api.post('/operations/price-rules', values);
        message.success('策略已添加');
      }
      setModalOpen(false);
      loadRules();
    } catch (e) { message.error('操作失败'); }
  };

  const handleDelete = async (id) => {
    await api.delete('/operations/price-rules/' + id);
    message.success('已删除');
    loadRules();
  };

  const columns = [
    { title: '策略名称', dataIndex: 'name', key: 'name' },
    { title: '类型', dataIndex: 'rule_type', key: 'type', render: v => <Tag color='blue'>{ruleTypeLabels[v] || v}</Tag> },
    { title: '调整', key: 'adj', render: (_, r) => {
      const sign = r.adjustment >= 0 ? '+' : '';
      const val = r.adjustment_type === 'percent' ? sign + r.adjustment + '%' : sign + '¥' + r.adjustment;
      return <span style={{ color: r.adjustment >= 0 ? '#f5222d' : '#52c41a', fontWeight: 'bold' }}>{val}</span>;
    }},
    { title: '条件', key: 'cond', render: (_, r) => {
      if (r.rule_type === 'long_stay') return '连住 ≥ ' + r.min_stay_nights + '晚';
      if (r.rule_type === 'early_bird') return '提前 ≥ ' + r.advance_days + '天';
      return '-';
    }},
    { title: '优先级', dataIndex: 'priority', key: 'priority' },
    { title: '启用', dataIndex: 'is_active', key: 'active', render: v => v ? <Tag color='green'>是</Tag> : <Tag color='default'>否</Tag> },
    { title: '操作', key: 'action', render: (_, r) => (
      <Space>
        <Button size='small' onClick={() => { setEditingRule(r); form.setFieldsValue(r); setModalOpen(true); }}>编辑</Button>
        <Popconfirm title='确定删除此策略？' onConfirm={() => handleDelete(r.id)}>
          <Button size='small' danger>删除</Button>
        </Popconfirm>
      </Space>
    )},
  ];

  return (
    <Card
      title={<><DollarOutlined /> 房价策略管理</>}
      extra={<Button type='primary' icon={<PlusOutlined />} onClick={() => { setEditingRule(null); form.resetFields(); form.setFieldsValue({ adjustment_type: 'percent', priority: 0, is_active: true, min_stay_nights: 2, advance_days: 7 }); setModalOpen(true); }}>添加策略</Button>}
    >
      <Table dataSource={rules} columns={columns} rowKey='id' size='small' loading={loading} pagination={false}
        locale={{ emptyText: '暂无价格策略，点击"添加策略"创建' }}
      />

      <Modal title={editingRule ? '编辑策略' : '添加策略'} open={modalOpen} onOk={handleSave} onCancel={() => setModalOpen(false)} width={520}>
        <Form form={form} layout='vertical'>
          <Form.Item name='name' label='策略名称' rules={[{ required: true }]}>
            <Input placeholder='如: 周末加价20%' />
          </Form.Item>
          <Form.Item name='rule_type' label='策略类型' rules={[{ required: true }]}>
            <Select options={Object.entries(ruleTypeLabels).map(([k, v]) => ({ value: k, label: v }))} />
          </Form.Item>
          <Form.Item name='adjustment_type' label='调整方式' rules={[{ required: true }]}>
            <Select options={[{ value: 'percent', label: '百分比 (%)' }, { value: 'fixed', label: '固定金额 (¥)' }]} />
          </Form.Item>
          <Form.Item name='adjustment' label='调整值' rules={[{ required: true }]}>
            <InputNumber style={{ width: '100%' }} placeholder='正数加价，负数折扣' />
          </Form.Item>
          <Form.Item name='min_stay_nights' label='连住最少天数（仅连住折扣）'>
            <InputNumber min={1} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name='advance_days' label='提前预订天数（仅早鸟优惠）'>
            <InputNumber min={1} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name='priority' label='优先级（数字越大越优先）'>
            <InputNumber min={0} max={100} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name='is_active' label='启用' valuePropName='checked'>
            <Switch />
          </Form.Item>
        </Form>
      </Modal>
    </Card>
  );
}
