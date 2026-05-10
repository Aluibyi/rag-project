#!/bin/bash

echo "==================================="
echo "   RAG项目一键安装脚本"
echo "==================================="

# 1. 检查并安装uv
echo "【1/7】检查uv工具..."
if ! command -v uv &> /dev/null; then
    echo "未检测到uv，请先手动安装："
    echo "在PowerShell（管理员）中运行："
    echo "powershell -ExecutionPolicy ByPass -c \"irm https://astral.sh/uv/install.ps1 | iex\""
    echo "安装后请重启终端再运行此脚本"
    exit 1
fi
echo "✓ uv已安装"

# 2. 安装后端依赖
echo "【2/7】安装后端依赖..."
cd backend
uv sync
cd ..
echo "✓ 后端依赖安装完成"

# 3. 安装Django依赖
echo "【3/7】安装Django用户服务依赖..."
cd DjangoUserService
uv sync
cd ..
echo "✓ Django依赖安装完成"

# 4. 创建数据目录
echo "【4/7】创建数据目录..."
mkdir -p backend/data/chromadb
mkdir -p backend/data/md5_hex_store
echo "✓ 数据目录创建完成"

# 5. 检查环境配置
echo "【5/7】检查环境配置..."
if [ ! -f backend/.env ]; then
    echo "✗ backend/.env 不存在，请参考 backend/.env.example 创建"
fi
if [ ! -f DjangoUserService/.env ]; then
    echo "✗ DjangoUserService/.env 不存在，请复制 .env.example 并配置"
    echo "执行: cp DjangoUserService/.env.example DjangoUserService/.env"
fi
echo "✓ 环境配置检查完成"

# 6. 运行Django迁移
echo "【6/7】运行Django数据库迁移..."
cd DjangoUserService
uv run python manage.py makemigrations
uv run python manage.py migrate
cd ..
echo "✓ 数据库迁移完成"

# 7. 完成
echo "【7/7】安装完成！"
echo ""
echo "==================================="
echo "   下一步：启动服务"
echo "==================================="
echo ""
echo "请在3个独立的终端中分别运行："
echo ""
echo "终端1 (Django用户服务):"
echo "  cd DjangoUserService && uv run python manage.py runserver 8001"
echo ""
echo "终端2 (FastAPI后端):"
echo "  cd backend && uv run uvicorn main:app --reload"
echo ""
echo "终端3 (Vue前端):"
echo "  cd front && npm run dev"
echo ""
echo "==================================="
echo "   访问地址"
echo "==================================="
echo "前端界面: http://localhost:3000"
echo "后端API:  http://localhost:8000/docs"
echo "用户服务: http://localhost:8001"
echo "==================================="
