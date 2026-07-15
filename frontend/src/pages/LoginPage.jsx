import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card, Form, Input, Button, message, Checkbox } from 'antd';
import { UserOutlined, LockOutlined } from '@ant-design/icons';
import axios from 'axios';
import useAuthStore from '../stores/authStore';

export default function LoginPage() {
  const [loading, setLoading] = useState(false);
  const login = useAuthStore(s => s.login);
  const navigate = useNavigate();
  const [form] = Form.useForm();
  const [remember, setRemember] = useState(true);

  const handleLogin = async (values) => {
    if (!values || !values.username || !values.password) {
      message.warning('请输入用户名和密码');
      return;
    }
    setLoading(true);
    try {
      const res = await axios.post('/api/auth/login', {
        username: values.username,
        password: values.password,
      });
      if (remember) {
        localStorage.setItem('autohotel_remember', '1');
      } else {
        localStorage.removeItem('autohotel_remember');
      }
      login(res.data.token, {
        username: res.data.username,
        display_name: res.data.display_name,
        role: res.data.role,
      });
      message.success('欢迎回来, ' + res.data.display_name);
      navigate('/');
    } catch (e) {
      const detail = e.response?.data?.detail;
      if (detail) {
        message.error(detail);
      } else if (e.response?.status === 401) {
        message.error('用户名或密码错误');
      } else if (e.code === 'ERR_NETWORK') {
        message.error('无法连接服务器，请确认后端已启动');
      } else {
        message.error('登录失败，请重试');
      }
    }
    setLoading(false);
  };

  return (
    <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', minHeight: '100vh', background: 'linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%)' }}>
      <Card style={{ width: 400, boxShadow: '0 8px 32px rgba(0,0,0,0.3)' }} title={<div style={{ textAlign: 'center', fontSize: 24 }}>AutoHotel</div>}>
        <Form form={form} onFinish={handleLogin} size='large' initialValues={{ username: 'admin', password: 'admin123' }}>
          <Form.Item name='username' rules={[{ required: true, message: '请输入用户名' }]}>
            <Input prefix={<UserOutlined />} placeholder='用户名' autoComplete='username' />
          </Form.Item>
          <Form.Item name='password' rules={[{ required: true, message: '请输入密码' }]}>
            <Input.Password prefix={<LockOutlined />} placeholder='密码' autoComplete='current-password' />
          </Form.Item>
          <Form.Item>
            <Checkbox checked={remember} onChange={e => setRemember(e.target.checked)}>记住登录状态</Checkbox>
          </Form.Item>
          <Form.Item>
            <Button type='primary' htmlType='submit' loading={loading} block size='large'>登录</Button>
          </Form.Item>
        </Form>
        <div style={{ textAlign: 'center', color: '#888', fontSize: 12 }}>
          默认账号: admin / admin123
        </div>
      </Card>
    </div>
  );
}
