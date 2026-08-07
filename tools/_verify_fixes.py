import sys
sys.stdout.reconfigure(encoding='utf-8')

# Verify smart_assign.py
fp = r'E:\codeX\AutoHotel\backend\app\services\smart_assign.py'
with open(fp, encoding='utf-8') as f:
    c = f.read()
if 'room_type_map' in c:
    print('FAIL: smart_assign.py still has room_type_map')
else:
    print('OK: smart_assign.py')

# Verify SelfCheckIn.jsx
fp2 = r'E:\codeX\AutoHotel\frontend\src\pages\SelfCheckIn.jsx'
with open(fp2, encoding='utf-8') as f:
    c2 = f.read()
if 'error && <div style={{ color: \"#ff4d4f\"' in c2 and '自动分配房间' in c2:
    print('OK: SelfCheckIn.jsx')
else:
    print('CHECK: SelfCheckIn.jsx - may need review')

# Verify all fixed files
checks = {
    'alert_engine.py': '告警升级',
    'trajectory_service.py': '离店检测',
    'surveillance_service.py': '心跳超时',
    'main.py': '轨迹分析',
    'bookings.py': '查询订单列表',
    'rooms.py': '查询房间列表',
    'auth.py': '用户登录',
    'dashboard.py': '仪表盘统计',
}
for fname, keyword in checks.items():
    for root_dir in [r'E:\codeX\AutoHotel\backend\app\services', r'E:\codeX\AutoHotel\backend\app\api', r'E:\codeX\AutoHotel\backend\app']:
        import os
        fpath = os.path.join(root_dir, fname)
        if os.path.exists(fpath):
            with open(fpath, encoding='utf-8') as f:
                content = f.read()
            if keyword in content:
                print(f'OK: {fname}')
            else:
                print(f'FAIL: {fname} - missing keyword')
            break
