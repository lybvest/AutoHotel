import { useState, useEffect, lazy, Suspense } from 'react';
import { BrowserRouter, Routes, Route, Link, useLocation, useNavigate, Navigate } from 'react-router-dom';
import { Layout, Menu, Badge, theme, Button, Dropdown, Spin } from 'antd';
import {
  DashboardOutlined, HomeOutlined, UserAddOutlined, BookOutlined, CalendarOutlined,
  ClearOutlined, AlertOutlined, TeamOutlined, VideoCameraOutlined,
  MenuFoldOutlined, MenuUnfoldOutlined, LogoutOutlined, SettingOutlined,
  UserOutlined, AuditOutlined, BarChartOutlined, HistoryOutlined, ToolOutlined, DollarOutlined, WalletOutlined, StopOutlined
} from '@ant-design/icons';
import ErrorBoundary from "./components/ErrorBoundary";
import LoginPage from './pages/LoginPage';
import { getAlerts } from './api';
import useAuthStore from './stores/authStore';

const Dashboard = lazy(() => import('./pages/Dashboard'));
const RoomManagement = lazy(() => import('./pages/RoomManagement'));
const CalendarPage = lazy(() => import('./pages/CalendarPage'));
const FrontDesk = lazy(() => import('./pages/FrontDesk'));
const Bookings = lazy(() => import('./pages/Bookings'));
const Cleaning = lazy(() => import('./pages/Cleaning'));
const Alerts = lazy(() => import('./pages/Alerts'));
const Visitors = lazy(() => import('./pages/Visitors'));
const Surveillance = lazy(() => import('./pages/Surveillance'));
const SettingsPage = lazy(() => import('./pages/SettingsPage'));
const ReportsPage = lazy(() => import('./pages/ReportsPage'));
const AuditLogPage = lazy(() => import('./pages/AuditLogPage'));
const GuestHistoryPage = lazy(() => import('./pages/GuestHistoryPage'));
const MaintenancePage = lazy(() => import('./pages/MaintenancePage'));
const DepositManagement = lazy(() => import('./pages/DepositManagement'));
const BlacklistPage = lazy(() => import('./pages/BlacklistPage'));
const DeviceMonitor = lazy(() => import('./pages/DeviceMonitor'));
const SelfCheckIn = lazy(() => import('./pages/SelfCheckIn'));
const PriceRulesPage = lazy(() => import('./pages/PriceRulesPage'));

const { Header, Sider, Content } = Layout;

const menuItems = [
  { key: '/', icon: <DashboardOutlined />, label: '仪表盘' },
  { key: '/rooms', icon: <HomeOutlined />, label: '房态管理' },
  { key: '/calendar', icon: <CalendarOutlined />, label: '房态日历' },
  { key: '/front-desk', icon: <UserAddOutlined />, label: '前台接待' },
  { key: '/bookings', icon: <BookOutlined />, label: '订单管理' },
  { key: '/guests', icon: <HistoryOutlined />, label: '客人画像' },
  { key: '/cleaning', icon: <ClearOutlined />, label: '清洁调度' },
  { key: '/maintenance', icon: <ToolOutlined />, label: '维修工单' },
  { key: '/price-rules', icon: <DollarOutlined />, label: '房价策略' },
  { key: '/deposit', icon: <WalletOutlined />, label: '押金管理' },
  { key: '/blacklist', icon: <StopOutlined />, label: '黑名单' },
  { key: '/devices', icon: <VideoCameraOutlined />, label: '设备监控' },
  { key: '/alerts', icon: <AlertOutlined />, label: '预警中心' },
  { key: '/visitors', icon: <TeamOutlined />, label: '访客管理' },
  { key: '/surveillance', icon: <VideoCameraOutlined />, label: '监控追踪' },
  { key: '/reports', icon: <BarChartOutlined />, label: '营业报表' },
  { key: '/audit', icon: <AuditOutlined />, label: '审计日志' },
  { key: '/self-checkin', icon: <UserOutlined />, label: '自助入住' },
  { key: '/settings', icon: <SettingOutlined />, label: '系统设置' },
];

function AppLayout() {
  const [collapsed, setCollapsed] = useState(false);
  const [alertCount, setAlertCount] = useState(0);
  const location = useLocation();
  const navigate = useNavigate();
  const { token: { colorBgContainer, borderRadiusLG } } = theme.useToken();
  const { user, logout, isLoggedIn } = useAuthStore();

  useEffect(() => {
    if (!isLoggedIn) return;
    const fetchAlerts = async () => {
      try { const res = await getAlerts(false); setAlertCount(res.data.length); } catch (e) {}
    };
    fetchAlerts();
    const interval = setInterval(fetchAlerts, 30000);
    return () => clearInterval(interval);
  }, [isLoggedIn]);

  const handleLogout = () => { logout(); navigate('/login'); };

  const userMenu = {
    items: [
      { key: 'user', label: `${user?.display_name || ''} (${user?.role || ''})`, disabled: true },
      { type: 'divider' },
      { key: 'logout', icon: <LogoutOutlined />, label: '退出登录', onClick: handleLogout },
    ]
  };

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Sider trigger={null} collapsible collapsed={collapsed} theme="dark" width={200}>
        <div style={{ height: 64, display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#fff', fontSize: collapsed ? 16 : 20, fontWeight: 'bold', whiteSpace: 'nowrap', overflow: 'hidden' }}>
          {collapsed ? '🏨' : '🏨 AutoHotel'}
        </div>
        <Menu theme="dark" mode="inline" selectedKeys={[location.pathname]} items={menuItems.map(item => {
          if (item.key === '/alerts') {
            return { key: item.key, icon: item.icon, label: <Badge count={alertCount} size="small" offset={[10, 0]}><Link to={item.key} style={{ color: 'inherit' }}>{item.label}</Link></Badge> };
          }
          return { key: item.key, icon: item.icon, label: <Link to={item.key} style={{ color: 'inherit' }}>{item.label}</Link> };
        })} />
      </Sider>
      <Layout>
        <Header style={{ padding: '0 24px', background: colorBgContainer, display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <div style={{ fontSize: 18, cursor: 'pointer' }} onClick={() => setCollapsed(!collapsed)}>
            {collapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />}
          </div>
          <Dropdown menu={userMenu} placement="bottomRight">
            <Button type="text" icon={<UserOutlined />} style={{ fontSize: 14 }}>{user?.display_name || '用户'}</Button>
          </Dropdown>
        </Header>
        <Content style={{ margin: 16, padding: 24, background: colorBgContainer, borderRadius: borderRadiusLG, minHeight: 280, overflow: 'auto' }}>
          <ErrorBoundary>
          <Suspense fallback={<Spin size="large" style={{ display: 'block', margin: '100px auto' }} />}>
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/rooms" element={<RoomManagement />} />
            <Route path="/calendar" element={<CalendarPage />} />
            <Route path="/front-desk" element={<FrontDesk />} />
            <Route path="/bookings" element={<Bookings />} />
            <Route path="/guests" element={<GuestHistoryPage />} />
            <Route path="/cleaning" element={<Cleaning />} />
            <Route path="/maintenance" element={<MaintenancePage />} />
            <Route path="/price-rules" element={<PriceRulesPage />} />
            <Route path="/deposit" element={<DepositManagement />} />
            <Route path="/blacklist" element={<BlacklistPage />} />
            <Route path="/devices" element={<DeviceMonitor />} />
            <Route path="/alerts" element={<Alerts />} />
            <Route path="/visitors" element={<Visitors />} />
            <Route path="/surveillance" element={<Surveillance />} />
            <Route path="/reports" element={<ReportsPage />} />
            <Route path="/audit" element={<AuditLogPage />} />
            <Route path="/self-checkin" element={<SelfCheckIn />} />
            <Route path="/settings" element={<SettingsPage />} />
          </Routes>
          </Suspense>
          </ErrorBoundary>
        </Content>
      </Layout>
    </Layout>
  );
}

function AuthGuard({ children }) {
  const isLoggedIn = useAuthStore(s => s.isLoggedIn);
  if (!isLoggedIn) return <Navigate to="/login" replace />;
  return children;
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/*" element={<AuthGuard><ErrorBoundary><AppLayout /></ErrorBoundary></AuthGuard>} />
      </Routes>
    </BrowserRouter>
  );
}
