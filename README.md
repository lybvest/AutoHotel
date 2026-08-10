# AutoHotel —— 智慧酒店管理系统

酒店日常运营一站式管理平台，覆盖前台接待、房态管理、订单预定、清洁调度、维修工单、监控追踪、人脸识别、OTA 对接等全流程。

## 技术栈

| 层 | 技术 |
|---|------|
| 后端 | Python FastAPI + SQLAlchemy (async) + PostgreSQL/SQLite |
| 前端 | React 19 + Ant Design 6 + Vite + ECharts |
| 数据库 | PostgreSQL (生产) / SQLite (开发) + pgvector 向量检索 |
| 缓存 | Redis |
| AI | YOLOv8-face + MobileNetV3 + InsightFace (人脸检测/识别) |
| 部署 | Docker + Nginx |

## 快速开始

### 环境要求

- Python 3.12+
- Node.js 18+
- PostgreSQL 16+ (生产) 或 SQLite (开发)

### 1. 克隆项目

`ash
git clone https://github.com/lybvest/AutoHotel.git
cd AutoHotel
`

### 2. 启动后端

`ash
cd backend
python -m venv venv

# Windows
venv\Scripts\activate
# macOS/Linux
source venv/bin/activate

pip install -r requirements.txt

# 复制配置文件
cp .env.example .env
# 编辑 .env，将 DATABASE_URL 改为 SQLite 开发模式:
# DATABASE_URL=sqlite+aiosqlite:///autohotel.db

# 导入种子数据（房型、房间、管理员账号）
python seed.py

# 启动服务
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
`

### 3. 启动前端

`ash
cd frontend
npm install
npm run dev
`

前端运行在 http://localhost:5180，API 自动代理到后端 http://localhost:8000。

### 4. 登录

- 账号：dmin
- 密码：dmin123

### Docker 部署

`ash
docker-compose up -d
`

启动 PostgreSQL + Redis + 后端 + 前端 Nginx 全套服务。

## 功能模块

### 仪表盘
房间状态统计（空闲/入住/脏房/维修/预定）、今日营收、入住退房数、近 7 天营收趋势图、待处理预警数量。

### 房态管理
按楼层查看房间卡片，状态颜色标识：空闲(绿)、已入住(红)、脏房(黄)、维修(灰)、已预定(蓝)。支持设置状态时间范围（如 08/10-08/15 维修），快速预定，状态变更自动创建清洁任务或维修工单。

### 房态日历
14 天日历视图，所有房间每日状态一目了然。手动状态（脏房/维修）严格按时间范围显示，订单状态（入住/预定）严格按订单日期显示。颜色标识：空=绿、订=蓝、住=红、脏=黄、修=灰。

### 前台接待
一站式入住/退房办理，身份证号自动查询客人档案，人脸采集与比对，自动分房推荐，门锁密码自动生成。

### 订单管理
支持散客、美团、飞猪、携程多来源。订单状态：待确认 → 已确认 → 已入住 → 已退房。No-Show 标记、取消处理、押金管理（收取/退还/扣款）。

### 自助入住
6 步入住流程：身份证 → 人脸 → 选房型 → 分配 → 付款 → 入住。房型选择带实时可用数量，二维码模拟支付。

### 客人画像
客人历史入住记录、身份证号搜索、黑名单管理。

### 清洁调度
退房自动创建清洁任务，清洁员接单 → 清洁中 → 完成 → 验收，完成后房间自动归位为空闲。

### 维修工单
房间故障报修 → 维修中 → 验收，维修费用记录。

### 房价策略
平日/周末/节假日/连住折扣/早鸟优惠，按房型配置，支持百分比或固定金额调整。

### 访客管理
访客登记、限时通行、离开注销。

### 预警中心
陌生人检测、尾随告警、宵禁违规、长时间无活动、门锁低电量、摄像头离线。告警升级（WARNING → CRITICAL），WebSocket 实时推送。

### 监控追踪
9 路摄像头配置，客人轨迹查询与回放，陌生人记录，宵禁管理（24:00-06:00 自动拦截）。

### 营业报表
日结/班结统计、营收趋势、Excel 导出。

### 系统设置
酒店名称、宵禁时间等配置，员工账号管理，审计日志。

## 项目结构

`
AutoHotel/
├── backend/                    # 后端
│   ├── app/
│   │   ├── api/                # API 路由 (17 个模块)
│   │   ├── core/               # 配置、数据库、安全
│   │   ├── models/             # SQLAlchemy 数据模型 (20+ 表)
│   │   ├── schemas/            # Pydantic 请求/响应模型
│   │   └── services/           # 业务逻辑层 (16 个服务)
│   │       └── face_recognition/  # 人脸识别引擎 + pgvector
│   ├── data/                   # 模型文件、快照
│   ├── alembic/                # 数据库迁移
│   ├── seed.py                 # 种子数据
│   └── requirements.txt
├── frontend/                   # 前端
│   ├── src/
│   │   ├── pages/              # 页面组件 (19 个)
│   │   ├── components/         # 通用组件
│   │   ├── api/                # API 调用层
│   │   ├── stores/             # 状态管理 (Zustand)
│   │   └── hooks/              # 自定义 Hooks
│   └── package.json
├── tests/                      # 测试 (47 个 API 集成测试)
├── tools/                      # 辅助脚本
│   ├── migrate_to_postgres.py  # SQLite → PostgreSQL 迁移
│   ├── enroll_face.py          # 人脸注册
│   └── download_model.py       # 模型下载
├── docs/                       # 文档
├── docker-compose.yml
└── nginx.conf
`

## 测试

`ash
cd backend
python -m pytest ../tests/ -v
`

47 个 API 集成测试覆盖：认证、房间、客人、订单、清洁、仪表盘、预警、访客、系统配置、智能选房、监控、审计等全部模块。

## PostgreSQL + pgvector

生产环境推荐使用 PostgreSQL 并启用 pgvector 扩展，用于人脸特征向量的高效相似度检索。

`ash
# 1. 启动 PostgreSQL（确保已安装 pgvector 扩展）
# 2. 配置 .env
DATABASE_URL=postgresql+asyncpg://autohotel:autohotel_secret@localhost:5432/autohotel

# 3. 运行迁移
python tools/migrate_to_postgres.py
`

## 待开发

- [ ] OTA 平台实际 API 对接（美团/飞猪/携程）
- [ ] 身份证读卡器硬件对接
- [ ] WiFi 智能门锁 MQTT 对接
- [ ] RTSP 摄像头实时拉流
- [ ] 公安旅业系统 (PSB) 数据上传
- [ ] 微信/飞书通知推送
- [ ] 微信小程序端
- [ ] Electron 前台桌面终端
- [ ] 消防/烟感报警联动
- [ ] CI/CD 流水线

## License

MIT
