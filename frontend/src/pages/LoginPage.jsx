import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Form, Input, Button, message, Checkbox } from 'antd';
import { UserOutlined, LockOutlined, HomeOutlined, VideoCameraOutlined, ClearOutlined } from '@ant-design/icons';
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
    <div className="login-wrap">
      <div className="login-brand">
        <div className="login-brand-inner">
          <div className="lb-mark">A</div>
          <div className="lb-name">AutoHotel</div>
          <div className="lb-sub">智慧酒店运营管理平台</div>
          <div className="lb-rule" />
          <ul className="lb-features">
            <li>
              <span className="lb-feat-icon"><HomeOutlined /></span>
              房态总览 · 前台接待 · 订单预订一站式办理
            </li>
            <li>
              <span className="lb-feat-icon"><VideoCameraOutlined /></span>
              九路监控 · 客人轨迹追踪与陌生人预警
            </li>
            <li>
              <span className="lb-feat-icon"><ClearOutlined /></span>
              退房自动派发清洁任务，完成即归位上架
            </li>
          </ul>
        </div>
        <div className="lb-foot">SINCE 2026 · HOTEL OPERATION SUITE</div>
      </div>
      <div className="login-panel">
        <div className="login-form-box">
          <div className="login-form-title">欢迎回来</div>
          <div className="login-form-sub">请登录您的管理账号，进入运营后台</div>
          <Form form={form} onFinish={handleLogin} size="large" initialValues={{ username: 'admin', password: 'admin123' }}>
            <Form.Item name="username" rules={[{ required: true, message: '请输入用户名' }]}>
              <Input prefix={<UserOutlined style={{ color: '#b08d57' }} />} placeholder="用户名" autoComplete="username" />
            </Form.Item>
            <Form.Item name="password" rules={[{ required: true, message: '请输入密码' }]}>
              <Input.Password prefix={<LockOutlined style={{ color: '#b08d57' }} />} placeholder="密码" autoComplete="current-password" />
            </Form.Item>
            <Form.Item style={{ marginBottom: 14 }}>
              <Checkbox checked={remember} onChange={e => setRemember(e.target.checked)}>记住登录状态</Checkbox>
            </Form.Item>
            <Form.Item>
              <Button type="primary" htmlType="submit" loading={loading} block size="large">登 录</Button>
            </Form.Item>
          </Form>
          <div className="login-hint">
            默认账号 admin / admin123 —— 演示环境仅限内部使用
          </div>
        </div>
      </div>
    </div>
  );
}
