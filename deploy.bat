@echo off
chcp 65001 >nul
title AutoHotel 一键部署

echo ========================================
echo   AutoHotel 智慧酒店管理系统 - 部署脚本
echo ========================================
echo.

:: 检查 Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [错误] 未找到 Python，请先安装 Python 3.12+
    pause
    exit /b 1
)

:: 检查 Node.js
node --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [错误] 未找到 Node.js，请先安装 Node.js 18+
    pause
    exit /b 1
)

:: 创建虚拟环境
if not exist "venv" (
    echo [1/5] 创建 Python 虚拟环境...
    python -m venv venv
)

:: 安装后端依赖
echo [2/5] 安装后端依赖...
venv\Scripts\python.exe -m pip install -r backend\requirements.txt -q

:: 安装前端依赖
echo [3/5] 安装前端依赖...
cd frontend
call npm install --silent
cd ..

:: 初始化数据库
echo [4/5] 初始化数据库...
cd backend
..\venv\Scripts\python.exe seed.py
cd ..

:: 启动服务
echo [5/5] 启动服务...
echo.
echo 后端 API: http://localhost:8000
echo 前端界面: http://localhost:5173
echo 默认账号: admin / admin123
echo.
echo 按 Ctrl+C 停止所有服务
echo ========================================

:: 启动后端
start "AutoHotel-API" cmd /c "cd backend && ..\venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000"

:: 启动前端
start "AutoHotel-Web" cmd /c "cd frontend && npx vite --port 5173"

echo 服务已启动！
pause
