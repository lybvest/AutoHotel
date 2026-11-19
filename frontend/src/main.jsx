import React from 'react';
import ReactDOM from 'react-dom/client';
import { ConfigProvider } from 'antd';
import zhCN from 'antd/locale/zh_CN';
import dayjs from 'dayjs';
import 'dayjs/locale/zh-cn';
import App from './App';
import './index.css';

dayjs.locale('zh-cn');

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <ConfigProvider
      locale={zhCN}
      theme={{
        token: {
          colorPrimary: '#2e5e4e',
          colorInfo: '#2e5e4e',
          colorLink: '#2e5e4e',
          colorBgLayout: '#f4f2ec',
          colorTextBase: '#26302b',
          borderRadius: 8,
          fontFamily: "'Segoe UI', 'PingFang SC', 'Microsoft YaHei', 'Helvetica Neue', sans-serif",
          fontSize: 14,
        },
        components: {
          Layout: {
            siderBg: '#15201b',
            headerBg: 'rgba(255,255,255,0.86)',
            headerHeight: 60,
          },
          Menu: {
            darkItemBg: '#15201b',
            darkItemColor: '#9baba0',
            darkItemHoverColor: '#e8dcc2',
            darkItemHoverBg: 'rgba(255,255,255,0.05)',
            darkItemSelectedColor: '#f2e9d8',
            darkItemSelectedBg: 'rgba(176,141,87,0.16)',
          },
          Card: {
            borderRadiusLG: 12,
            boxShadowTertiary: '0 1px 2px rgba(38,48,43,0.05), 0 4px 16px rgba(38,48,43,0.06)',
          },
          Table: {
            headerBg: '#f7f5f0',
            headerColor: '#6b756f',
          },
          Button: {
            primaryShadow: 'none',
          },
        },
      }}
    >
      <App />
    </ConfigProvider>
  </React.StrictMode>
);
