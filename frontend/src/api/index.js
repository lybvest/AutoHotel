import axios from 'axios';

const api = axios.create({
  baseURL: '/api',
  timeout: 10000,
});

api.interceptors.request.use(config => {
  const token = localStorage.getItem('autohotel_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  res => res,
  err => {
    if (err.response?.status === 401) {
      localStorage.removeItem('autohotel_token');
      localStorage.removeItem('autohotel_user');
      // 避免在登录页重复跳转
      if (!window.location.pathname.startsWith('/login')) {
        window.location.href = '/login';
      }
    }
    return Promise.reject(err);
  }
);

// 房间
export const getRooms = (params) => api.get('/rooms', { params });
export const getRoomTypesAvailability = () => api.get('/rooms/types/availability');
export const getRoomTypes = () => api.get('/rooms/types');
export const createRoom = (data) => api.post('/rooms', data);
export const updateRoom = (id, data) => api.put(`/rooms/${id}`, data);
export const deleteRoom = (id) => api.delete(`/rooms/${id}`);

// 客人
export const searchGuests = (keyword) => api.get('/guests', { params: { keyword } });
export const getGuestByIdCard = (idCard) => api.get(`/guests/id-card/${idCard}`);

// 订单
export const getBookings = (params) => api.get('/bookings', { params });
export const createBooking = (data) => api.post('/bookings', data);
export const checkIn = (bookingId, data) => api.post(`/bookings/${bookingId}/check-in`, data);
export const checkOut = (bookingId, data) => api.post(`/bookings/${bookingId}/check-out`, data);

// 清洁
export const getCleaningTasks = (pendingOnly = true) => api.get('/cleaning/tasks', { params: { pending_only: pendingOnly } });
export const startCleaning = (taskId, cleaner) => api.post(`/cleaning/tasks/${taskId}/start`, null, { params: { cleaner } });
export const completeCleaning = (taskId, data) => api.post(`/cleaning/tasks/${taskId}/complete`, data);

// 预警
export const getAlerts = (resolved) => api.get('/alerts', { params: { resolved } });
export const resolveAlert = (id) => api.post(`/alerts/${id}/resolve`);

// 访客
export const getVisitors = (insideOnly = false) => api.get('/visitors', { params: { inside_only: insideOnly } });
export const createVisitor = (data) => api.post('/visitors', data);
export const visitorCheckOut = (id) => api.post(`/visitors/${id}/check-out`);

// 仪表盘
export const getDashboardStats = () => api.get('/dashboard/stats');

// 监控
export const getCameras = () => api.get('/surveillance/cameras');
export const getGuestTrajectory = (guestId) => api.get(`/surveillance/trajectory/${guestId}`);
export const getStrangerLogs = () => api.get('/surveillance/strangers');

// 认证
export const login = (data) => api.post('/auth/login', data);
export const getMe = () => api.get('/auth/me');

// 系统配置
export const getSystemConfigs = () => api.get('/system/configs');
export const updateSystemConfig = (key, value) => api.put(`/system/configs/${key}`, { value });

export default api;

// 认证
export const getMaintenanceOrders = (status) => api.get('/operations/maintenance', { params: { status } });
export const createMaintenanceOrder = (data) => api.post('/operations/maintenance', data);
export const startMaintenance = (id, data) => api.post(`/operations/maintenance/${id}/start`, data);
export const completeMaintenance = (id, data) => api.post(`/operations/maintenance/${id}/complete`, data);
export const verifyMaintenance = (id) => api.post(`/operations/maintenance/${id}/verify`);

// 认证
export const getDepositRecords = (bookingId) => api.get(`/operations/deposit/${bookingId}`);
export const chargeDeposit = (bookingId, data) => api.post(`/operations/deposit/${bookingId}/charge`, data);
export const refundDeposit = (bookingId, data) => api.post(`/operations/deposit/${bookingId}/refund`, data);
export const deductDeposit = (bookingId, data) => api.post(`/operations/deposit/${bookingId}/deduct`, data);

// 认证
export const getPriceRules = () => api.get('/smart/price-rules');
export const createPriceRule = (data) => api.post('/smart/price-rules', data);
export const calculatePrice = (data) => api.post('/smart/calculate-price', data);

// OTA 对接
export const getOTAPlatforms = () => api.get('/ota/platforms');
export const updateOTAPlatform = (id, data) => api.put(`/ota/platforms/${id}`, data);
export const syncOTA = (platformName) => api.post('/ota/sync', { platform: platformName });

// 认证
export const getDailyReport = () => api.get('/report/daily');
export const getRevenueTrend = () => api.get('/dashboard/revenue-trend');

// 认证
export const getDeviceStatus = () => api.get('/surveillance/cameras');
export const getFaceWorkerStatus = () => api.get('/face-recognition/worker/status');

// ???
export const getBlacklist = () => api.get('/guests', { params: { blacklisted: true } });
export const addToBlacklist = (id, reason) => api.post(`/guests/${id}/blacklist`, { reason });
export const removeFromBlacklist = (id) => api.post(`/guests/${id}/unblacklist`);

// ??
export const getCalendarData = (startDate, endDate) => api.get('/calendar', { params: { start_date: startDate, end_date: endDate } });

// 认证
export const smartRecommend = (data) => api.post('/smart/recommend', data);

// 认证
export const getAuditLogs = (params) => api.get('/audit', { params });

// ??
export const exportBookings = (params) => api.get('/export/bookings', { params, responseType: 'blob' });
export const exportReport = (params) => api.get('/export/report', { params, responseType: 'blob' });

// 认证
export const getKnownFaces = () => api.get('/face-recognition/known-faces');
export const registerFace = (data) => api.post('/face-recognition/register', data);
export const matchFace = (data) => api.post('/face-recognition/match', data);
export const getFaceStats = () => api.get('/face-recognition/stats');
export const getTrajectory = (guestId) => api.get(`/face-recognition/trajectory/${guestId}`);
export const getTrajectories = (limit) => api.get('/face-recognition/trajectories', { params: { limit } });
export const handleStranger = (id, action, name) => api.post(`/face-recognition/strangers/${id}/handle`, { action, name });

// 认证??
export const createRoomType = (data) => api.post('/rooms/types', data);
export const updateRoomType = (id, data) => api.put(`/rooms/types/${id}`, data);
export const deleteRoomType = (id) => api.delete(`/rooms/types/${id}`);
export const setRoomDirty = (id) => api.post(`/rooms/${id}/set-dirty`);

// 认证
export const getGuestStatus = (guestId) => api.get(`/surveillance/analysis/guest-status/${guestId}`);
export const runTrajectoryAnalysis = () => api.post('/surveillance/analysis/run');
export const getCurfewInfo = () => api.get('/surveillance/analysis/curfew');
