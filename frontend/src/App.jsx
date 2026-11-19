import { useState, useEffect, lazy, Suspense } from 'react';
import { BrowserRouter, Routes, Route, useLocation, useNavigate, Navigate } from 'react-router-dom';
import { Layout, Menu, Badge, Button, Dropdown, Spin, Tooltip } from 'antd';
import {
  DashboardOutlined, HomeOutlined, UserAddOutlined, BookOutlined, CalendarOutlined,
  ClearOutlined, AlertOutlined, TeamOutlined, VideoCameraOutlined,
  MenuFoldOutlined, MenuUnfoldOutlined, LogoutOutlined, SettingOutlined,
  UserOutlined, AuditOutlined, BarChartOutlined, HistoryOutlined, ToolOutlined, DollarOutlined, WalletOutlined, StopOutlined,
  BellOutlined, KeyOutlined, DesktopOutlined,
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

const menuGroups = [
  {
    label: '总览',
    items: [{ key: '/', icon: <DashboardOutlined />, label: '仪表盘' }],
  },
  {
    label: '客房运营',
    items: [
      { key: '/rooms', icon: <HomeOutlined />, label: '房态管理' },
      { key: '/calendar', icon: <CalendarOutlined />, label: '房态日历' },
      { key: '/front-desk', icon: <UserAddOutlined />, label: '前台接待' },
      { key: '/bookings', icon: <BookOutlined />, label: '订单管理' },
      { key: '/guests', icon: <HistoryOutlined />, label: '客人画像' },
    ],
  },
  {
    label: '营销与收益',
    items: [
      { key: '/price-rules', icon: <DollarOutlined />, label: '房价策略' },
      { key: '/deposit', icon: <WalletOutlined />, label: '押金管理' },
      { key: '/reports', icon: <BarChartOutlined />, label: '营业报表' },
    ],
  },
  {
    label: '保洁与工程',
    items: [
      { key: '/cleaning', icon: <ClearOutlined />, label: '清洁调度' },
      { key: '/maintenance', icon: <ToolOutlined />, label: '维修工单' },
    ],
  },
  {
    label: '安全与监控',
    items: [
      { key: '/devices', icon: <DesktopOutlined />, label: '设备监控' },
      { key: '/alerts', icon: <AlertOutlined />, label: '预警中心' },
      { key: '/surveillance', icon: <VideoCameraOutlined />, label: '监控追踪' },
      { key: '/visitors', icon: <TeamOutlined />, label: '访客管理' },
      { key: '/blacklist', icon: <StopOutlined />, label: '黑名单' },
    ],
  },
  {
    label: '系统',
    items: [
      { key: '/self-checkin', icon: <KeyOutlined />, label: '自助入住' },
      { key: '/audit', icon: <AuditOutlined />, label: '审计日志' },
      { key: '/settings', icon: <SettingOutlined />, label: '系统设置' },
    ],
  },
];

const allMenu = menuGroups.flatMap(g => g.items);
const titleMap = Object.fromEntries(allMenu.map(i => [i.key, i.label]));

function AppLayout() {
  const [collapsed, setCollapsed] = useState(false);
  const [alertCount, setAlertCount] = useState(0);
  const location = useLocation();
  const navigate = useNavigate();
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

  const menuProps = menuGroups.map(g => ({
    key: g.label,
    type: 'group',
    label: g.label,
    children: g.items.map(item => {
      if (item.key === '/alerts' && alertCount > 0) {
        return {
          key: item.key, icon: item.icon,
          label: <Badge count={alertCount} size="small" offset={[14, -2]}>{item.label}</Badge>,
        };
      }
      return { key: item.key, icon: item.icon, label: item.label };
    }),
  }));

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Sider trigger={null} collapsible collapsed={collapsed} width={216} className="app-sider">
        <div className="brand-block">
          <div className="brand-mark">A</div>
          {!collapsed && (
            <div className="brand-text">
              <div className="brand-name">AutoHotel</div>
              <div className="brand-sub">智慧酒店管理</div>
            </div>
          )}
        </div>
        <div className="brand-rule" />
        <Menu
          className="app-menu"
          theme="dark"
          mode="inline"
          selectedKeys={[location.pathname]}
          items={menuProps}
          onClick={({ key }) => navigate(key)}
        />
      </Sider>
      <Layout>
        <Header className="app-header">
          <div className="header-left">
            <Button
              type="text"
              icon={collapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />}
              onClick={() => setCollapsed(!collapsed)}
              style={{ fontSize: 15, width: 42, height: 42 }}
            />
            <span className="header-title">{titleMap[location.pathname] || 'AutoHotel'}</span>
          </div>
          <div className="header-right">
            <Tooltip title={alertCount > 0 ? `${alertCount} 条待处理预警` : '暂无待处理预警'}>
              <div className="header-bell" onClick={() => navigate('/alerts')}>
                <BellOutlined />
                {alertCount > 0 && (
                  <Badge count={alertCount} size="small"
                    style={{ position: 'absolute', top: 4, right: 4 }} />
                )}
              </div>
            </Tooltip>
            <Dropdown menu={userMenu} placement="bottomRight">
              <Button type="text" className="header-user">
                <span className="header-avatar">
                  {user?.display_name?.[0] || <UserOutlined />}
                </span>
                <span style={{ fontSize: 13 }}>{user?.display_name || '用户'}</span>
              </Button>
            </Dropdown>
          </div>
        </Header>
        <Content className="app-content">
          <div className="page-fade" key={location.pathname}>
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
          </div>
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
