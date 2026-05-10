@echo off
chcp 65001 >nul
echo ===================================
echo    RAG项目一键启动脚本
echo ===================================
echo.
echo 此脚本将在3个独立窗口中启动所有服务
echo.

REM 检查uv是否安装
where uv >nul 2>&1
if %errorlevel% neq 0 (
    echo ✗ 错误：未检测到uv工具
    echo 请先运行 setup_all.bat 安装依赖
    pause
    exit /b 1
)

echo 【1/3】启动Django用户服务 (端口8001)...
start "Django用户服务" cmd /k "cd /d %~dp0DjangoUserService && uv run python manage.py runserver 8001"
timeout /t 3 /nobreak >nul

echo 【2/3】启动FastAPI后端 (端口8000)...
start "FastAPI后端" cmd /k "cd /d %~dp0backend && uv run uvicorn main:app --reload"
timeout /t 3 /nobreak >nul

echo 【3/3】启动Vue前端 (端口3000)...
start "Vue前端" cmd /k "cd /d %~dp0front && npm run dev"
timeout /t 3 /nobreak >nul

echo.
echo ===================================
echo    所有服务已启动！
echo ===================================
echo.
echo Django用户服务: http://localhost:8001
echo FastAPI后端:    http://localhost:8000
echo 前端界面:       http://localhost:3000
echo 后端API文档:    http://localhost:8000/docs
echo.
echo 关闭此窗口不会停止服务
echo 要停止所有服务，请关闭各个服务窗口
echo.
pause
