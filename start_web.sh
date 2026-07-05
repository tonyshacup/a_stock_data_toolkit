#!/bin/bash

# A股数据工具包 Web服务启动脚本
# 同时启动 FastAPI 和 Flask 服务

echo "========================================="
echo "A股数据工具包 Web服务启动中..."
echo "========================================="

# 检查Python环境
if ! command -v python3 &> /dev/null; then
    echo "错误: 未找到 python3 命令"
    exit 1
fi

# 检查依赖
echo "检查依赖包..."
python3 -c "import flask" 2>/dev/null || {
    echo "正在安装 Flask..."
    pip3 install flask flask-cors
}

python3 -c "import fastapi" 2>/dev/null || {
    echo "正在安装 FastAPI..."
    pip3 install fastapi uvicorn
}

python3 -c "import pandas" 2>/dev/null || {
    echo "正在安装 Pandas..."
    pip3 install pandas
}

python3 -c "import requests" 2>/dev/null || {
    echo "正在安装 Requests..."
    pip3 install requests
}

python3 -c "import pyarrow" 2>/dev/null || {
    echo "正在安装 PyArrow..."
    pip3 install pyarrow
}

# 创建必要的目录
echo "创建必要的目录..."
mkdir -p data logs reports web/templates web/static/css web/static/js web/static/images

# 启动服务
echo ""
echo "启动服务..."
echo "FastAPI API 服务: http://localhost:8000"
echo "Flask Web界面: http://localhost:5000"
echo "API文档: http://localhost:8000/docs"
echo ""
echo "按 Ctrl+C 停止服务"
echo "========================================="

# 在后台启动 FastAPI 服务
echo "启动 FastAPI 服务..."
cd api/v1
python3 main.py &
API_PID=$!
cd ../..

# 等待API服务启动
sleep 3

# 启动 Flask 服务
echo "启动 Flask 服务..."
cd web
python3 app.py &
WEB_PID=$!
cd ..

echo ""
echo "服务已启动！"
echo "FastAPI PID: $API_PID"
echo "Flask PID: $WEB_PID"

# 等待用户中断
wait

# 清理进程
echo ""
echo "正在停止服务..."
kill $API_PID 2>/dev/null
kill $WEB_PID 2>/dev/null
echo "服务已停止"