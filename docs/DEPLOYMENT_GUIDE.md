# A股全栈数据工具包 - 部署指南

## 目录

1. [概述](#概述)
2. [环境准备](#环境准备)
3. [本地部署](#本地部署)
4. [Docker部署](#docker部署)
5. [生产环境部署](#生产环境部署)
6. [监控系统](#监控系统)
7. [备份与恢复](#备份与恢复)
8. [性能调优](#性能调优)
9. [故障排除](#故障排除)

## 概述

本指南详细说明如何部署A股全栈数据工具包，包括开发环境、测试环境和生产环境的部署方案。系统支持多种部署方式，可根据实际需求选择合适的部署策略。

### 部署架构

```
┌─────────────────────────────────────┐
│           负载均衡 (Nginx)          │
│  ┌─────────────────────────────┐   │
│  │     Web服务器 (Flask)       │   │
│  └─────────────────────────────┘   │
│  ┌─────────────────────────────┐   │
│  │     API服务 (FastAPI)      │   │
│  └─────────────────────────────┘   │
└─────────────────────────────────────┘
┌─────────────────────────────────────┐
│           数据层                      │
│  ┌─────────────────────────────┐   │
│  │     Redis缓存             │   │
│  └─────────────────────────────┘   │
│  ┌─────────────────────────────┐   │
│  │     SQLite/PostgreSQL     │   │
│  └─────────────────────────────┘   │
└─────────────────────────────────────┘
┌─────────────────────────────────────┐
│           数据源                      │
│  ┌─────────────────────────────┐   │
│  │     外部API               │   │
│  └─────────────────────────────┘   │
└─────────────────────────────────────┘
```

## 环境准备

### 1. 系统要求

| 组件 | 最低配置 | 推荐配置 |
|------|----------|----------|
| CPU | 2核心 | 4核心+ |
| 内存 | 8GB | 16GB+ |
| 磁盘 | 50GB SSD | 100GB+ SSD |
| 网络 | 100Mbps | 1000Mbps |
| OS | Ubuntu 20.04/CentOS 8 | Ubuntu 22.04/CentOS 9 |

### 2. 软件依赖

```bash
# 更新系统
sudo apt update && sudo apt upgrade -y

# 安装基础工具
sudo apt install -y git curl wget unzip htop

# 安装Python 3.9+
sudo apt install -y python3.9 python3.9-venv python3.9-dev

# 安装Node.js (前端依赖)
curl -fsSL https://deb.nodesource.com/setup_18.x | sudo -E bash -
sudo apt-get install -y nodejs

# 安装Redis
sudo apt install -y redis-server

# 安装Nginx
sudo apt install -y nginx

# 安装Docker (可选)
sudo apt install -y docker.io docker-compose
```

### 3. 创建用户

```bash
# 创建应用用户
sudo useradd -m -s /bin/bash astock
sudo usermod -aG sudo astock

# 切换到应用用户
su - astock
```

## 本地部署

### 1. 克隆项目

```bash
# 克隆项目
git clone https://github.com/your-username/a-stock-data-toolkit.git
cd a-stock_data_toolkit

# 创建虚拟环境
python3.9 -m venv venv
source venv/bin/activate

# 安装依赖
pip install -r requirements.txt
pip install -e .
```

### 2. 配置环境

```bash
# 复制配置文件
cp config.yaml.example config.yaml

# 编辑配置
nano config.yaml
```

```yaml
# 本地开发配置
base_dir: /home/astock/a-stock-data-toolkit
data_dir: /home/astock/data
logs_dir: /home/astock/logs
reports_dir: /home/astock/reports

# 数据库配置
database:
  type: sqlite
  path: /home/astock/data/stock_data.db

# 缓存配置
cache:
  type: redis
  host: localhost
  port: 6379
  db: 0

# Web服务配置
web:
  host: 0.0.0.0
  port: 5000
  debug: true

# 更新时间
update_times:
  market: "09:30,15:00"
  sector: "16:00"
  northbound: "16:30"
  financials: "20:00"
```

### 3. 初始化数据库

```bash
# 创建必要目录
mkdir -p data logs reports

# 初始化数据库
python -m a_stock_data_toolkit.cli.commands db --init

# 运行迁移
python -m a_stock_data_toolkit.cli.commands db --migrate
```

### 4. 启动服务

```bash
# 方式1：启动Web服务
python start_web.sh

# 方式2：启动所有服务
python -m a_stock_data_toolkit.cli commands start --all

# 方式3：使用systemd (推荐)
sudo cp scripts/astock.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl start astock
sudo systemctl enable astock
```

### 5. 验证部署

```bash
# 检查服务状态
curl http://localhost:5000/api/v1/health

# 查看日志
tail -f logs/app.log

# 检查数据库
python -c "from core.database import get_db; print('数据库连接成功')"
```

## Docker部署

### 1. 准备Dockerfile

```dockerfile
# Dockerfile
FROM python:3.9-slim

# 设置工作目录
WORKDIR /app

# 安装系统依赖
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    && rm -rf /var/lib/apt/lists/*

# 复制requirements文件
COPY requirements.txt .

# 安装Python依赖
RUN pip install --no-cache-dir -r requirements.txt

# 复制应用代码
COPY . .

# 创建非root用户
RUN useradd -m -u 1000 astock
USER astock

# 暴露端口
EXPOSE 5000 8000

# 启动命令
CMD ["python", "-m", "a_stock_data_toolkit.web.app"]
```

### 2. 准备docker-compose.yml

```yaml
version: '3.8'

services:
  astock:
    build: .
    ports:
      - "5000:5000"
      - "8000:8000"
    volumes:
      - ./data:/app/data
      - ./logs:/app/logs
      - ./reports:/app/reports
      - ./config.yaml:/app/config.yaml
    depends_on:
      - redis
      - db
    environment:
      - DATABASE_URL=postgresql://astock:password@db:5432/astock
      - REDIS_URL=redis://redis:6379/0
    restart: unless-stopped

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data
    restart: unless-stopped

  db:
    image: postgres:15-alpine
    environment:
      POSTGRES_DB: astock
      POSTGRES_USER: astock
      POSTGRES_PASSWORD: password
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
    restart: unless-stopped

  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf
      - ./ssl:/etc/nginx/ssl
    depends_on:
      - astock
    restart: unless-stopped

volumes:
  redis_data:
  postgres_data:
```

### 3. 构建和启动

```bash
# 构建镜像
docker-compose build

# 启动服务
docker-compose up -d

# 查看状态
docker-compose ps
docker-compose logs -f
```

### 4. 使用Docker部署脚本

```bash
#!/bin/bash
# deploy.sh

set -e

echo "开始部署A股数据工具包..."

# 检查Docker
if ! command -v docker &> /dev/null; then
    echo "Docker未安装，请先安装Docker"
    exit 1
fi

# 构建镜像
echo "构建Docker镜像..."
docker-compose build

# 停止旧服务
echo "停止旧服务..."
docker-compose down

# 启动新服务
echo "启动新服务..."
docker-compose up -d

# 等待服务启动
echo "等待服务启动..."
sleep 30

# 健康检查
if curl -f http://localhost:5000/api/v1/health > /dev/null; then
    echo "✓ 部署成功！"
else
    echo "✗ 部署失败，请检查日志"
    docker-compose logs
    exit 1
fi
```

## 生产环境部署

### 1. 服务器配置

```bash
# 安装监控工具
sudo apt install -y supervisor prometheus node-exporter

# 配置防火墙
sudo ufw allow 22/tcp    # SSH
sudo ufw allow 80/tcp    # HTTP
sudo ufw allow 443/tcp   # HTTPS
sudo ufw --force enable

# 配置swap（可选）
sudo fallocate -l 8G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

### 2. 生产环境配置

```yaml
# config.production.yaml
base_dir: /opt/astock
data_dir: /var/astock/data
logs_dir: /var/astock/logs
reports_dir: /var/astock/reports

# 数据库配置
database:
  type: postgresql
  host: localhost
  port: 5432
  database: astock_prod
  username: astock
  password: ${DB_PASSWORD}

# Redis配置
redis:
  host: localhost
  port: 6379
  db: 0
  password: ${REDIS_PASSWORD}

# Web服务配置
web:
  host: 0.0.0.0
  port: 5000
  debug: false
  secret_key: ${SECRET_KEY}

# 日志配置
logging:
  level: INFO
  file: /var/astock/logs/app.log
  max_size: 100MB
  backup_count: 5

# 监控配置
monitoring:
  enabled: true
  metrics_port: 9090
  health_check_interval: 30
```

### 3. 使用systemd管理服务

```ini
# /etc/systemd/system/astock.service
[Unit]
Description=A-Stock Data Toolkit
After=network.target postgresql.service redis.service

[Service]
Type=forking
User=astock
Group=astock
WorkingDirectory=/opt/astock
Environment=PATH=/opt/astock/venv/bin
ExecStart=/opt/astock/venv/bin/python -m a_stock_data_toolkit.web.app
ExecReload=/bin/kill -HUP $MAINPID
Restart=on-failure
RestartSec=5
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
```

```bash
# 启动服务
sudo systemctl daemon-reload
sudo systemctl start astock
sudo systemctl enable astock

# 查看状态
sudo systemctl status astock
```

### 4. Nginx配置

```nginx
# /etc/nginx/sites-available/astock
server {
    listen 80;
    server_name astock.example.com;

    # 重定向到HTTPS
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl http2;
    server_name astock.example.com;

    # SSL配置
    ssl_certificate /etc/nginx/ssl/astock.crt;
    ssl_certificate_key /etc/nginx/ssl/astock.key;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;

    # 日志
    access_log /var/log/nginx/astock.access.log;
    error_log /var/log/nginx/astock.error.log;

    # 静态文件
    location /static {
        alias /opt/astock/web/static;
        expires 1d;
        add_header Cache-Control "public, no-transform";
    }

    # API代理
    location /api {
        proxy_pass http://localhost:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # 超时设置
        proxy_connect_timeout 60s;
        proxy_read_timeout 60s;
        proxy_send_timeout 60s;
    }

    # WebSocket代理
    location /ws {
        proxy_pass http://localhost:5000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # 缓冲设置
        proxy_buffering off;
        proxy_cache off;
    }

    # 健康检查
    location /health {
        proxy_pass http://localhost:5000/api/v1/health;
        access_log off;
    }
}
```

### 5. 启用SSL

```bash
# 使用Let's Encrypt获取SSL证书
sudo apt install -y certbot python3-certbot-nginx

# 获取证书
sudo certbot --nginx -d astock.example.com

# 自动续期
sudo crontab -e
# 添加以下行：
0 12 * * * /usr/bin/certbot renew --quiet
```

## 监控系统

### 1. Prometheus配置

```yaml
# prometheus.yml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: 'astock'
    static_configs:
      - targets: ['localhost:9090']
    metrics_path: /metrics
    scrape_interval: 15s

  - job_name: 'nginx'
    static_configs:
      - targets: ['localhost:9113']
```

### 2. Grafana仪表板

创建Grafana仪表板，包含以下指标：
- API响应时间
- 数据库查询时间
- 内存使用率
- CPU使用率
- 磁盘使用率
- 错误率
- 并发连接数

### 3. 日志监控

```bash
# 使用ELK栈
docker run -d --name elasticsearch -p 9200:9200 -e "discovery.type=single-node" elasticsearch:8.5.0
docker run -d --name kibana -p 5601:5601 --link elasticsearch:elasticsearch kibana:8.5.0
docker run -d --name logstash -p 5044:5044 --link elasticsearch:elasticsearch logstash:8.5.0
```

```yaml
# logstash.conf
input {
  beats {
    port => 5044
  }
}

filter {
  if [type] == "nginx" {
    grok {
      match => { "message" => "%{NGINXACCESS}" }
    }
  }
}

output {
  elasticsearch {
    hosts => ["elasticsearch:9200"]
  }
}
```

## 备份与恢复

### 1. 数据备份脚本

```bash
#!/bin/bash
# backup.sh

BACKUP_DIR="/backup/astock"
DATE=$(date +%Y%m%d_%H%M%S)
DATA_DIR="/var/astock/data"
DB_DIR="/var/lib/postgresql/data"

# 创建备份目录
mkdir -p $BACKUP_DIR

# 备份数据
echo "备份数据目录..."
tar -czf $BACKUP_DIR/data_$DATE.tar.gz $DATA_DIR

# 备份数据库
echo "备份数据库..."
pg_dump -U astock astock_prod > $BACKUP_DIR/db_$DATE.sql

# 压缩备份
echo "压缩备份文件..."
tar -czf $BACKUP_DIR/backup_$DATE.tar.gz -C $BACKUP_DIR data_$DATE.tar.gz db_$DATE.sql

# 清理临时文件
rm $BACKUP_DIR/data_$DATE.tar.gz $BACKUP_DIR/db_$DATE.sql

# 保留最近7天的备份
find $BACKUP_DIR -name "backup_*.tar.gz" -mtime +7 -delete

echo "备份完成: $BACKUP_DIR/backup_$DATE.tar.gz"
```

### 2. 自动备份设置

```bash
# 添加到crontab
crontab -e
# 添加以下行：
0 2 * * * /opt/astock/scripts/backup.sh
```

### 3. 数据恢复

```bash
#!/bin/bash
# restore.sh

BACKUP_FILE=$1
DATA_DIR="/var/astock/data"
DB_DIR="/var/astock/restore"

if [ -z "$BACKUP_FILE" ]; then
    echo "请指定备份文件"
    exit 1
fi

# 停止服务
sudo systemctl stop astock

# 解压备份
cd /tmp
tar -xzf $BACKUP_FILE
BACKUP_NAME=$(tar -tzf $BACKUP_FILE | head -1 | cut -d/ -f1)

# 恢复数据
sudo cp -r $BACKUP_NAME/data/* $DATA_DIR/

# 恢复数据库
sudo -u postgres psql -c "DROP DATABASE IF EXISTS astock_prod;"
sudo -u postgres psql -c "CREATE DATABASE astock_prod;"
sudo psql -U astock -d astock_prod < $BACKUP_NAME/db.sql

# 启动服务
sudo systemctl start astock

echo "恢复完成"
```

## 性能调优

### 1. 数据库优化

```sql
-- 创建索引
CREATE INDEX idx_market_code_date ON market_data(code, date);
CREATE INDEX idx_market_date ON market_data(date);
CREATE INDEX idx_stock_code ON stocks(code);

-- 优化查询
EXPLAIN ANALYZE SELECT * FROM market_data WHERE code = '000001' ORDER BY date DESC LIMIT 10;
```

### 2. Redis优化

```python
# Redis配置优化
redis_config = {
    'maxmemory': '8gb',
    'maxmemory-policy': 'allkeys-lru',
    'save': '900 1',      # 15分钟内至少有1个key改变则保存
    'save': '300 10',     # 5分钟内至少有10个key改变则保存
    'save': '60 10000',   # 1分钟内至少有10000个key改变则保存
    'appendonly': 'yes',
    'appendfsync': 'everysec'
}
```

### 3. 应用优化

```python
# 配置连接池
database_config = {
    'pool_size': 20,
    'max_overflow': 10,
    'pool_timeout': 30,
    'pool_recycle': 3600
}

# 配置缓存
cache_config = {
    'timeout': 300,  # 5分钟缓存
    'threshold': 1000,  # 最大缓存键数
    'key_prefix': 'astock_'
}
```

### 4. 系统级优化

```bash
# 调整文件描述符限制
echo "* soft nofile 65536" | sudo tee -a /etc/security/limits.conf
echo "* hard nofile 65536" | sudo tee -a /etc/security/limits.conf

# 调整内核参数
cat << EOF | sudo tee /etc/sysctl.conf
# 网络优化
net.core.somaxconn = 65535
net.ipv4.tcp_max_syn_backlog = 65535
net.ipv4.tcp_syncookies = 1

# 文件系统优化
fs.file-max = 100000
vm.swappiness = 10

# 内存优化
vm.vfs_cache_pressure = 50
EOF

# 应用配置
sudo sysctl -p
```

## 故障排除

### 1. 常见问题

#### 服务无法启动
```bash
# 检查日志
sudo journalctl -u astock -n 50

# 检查端口占用
sudo netstat -tlnp | grep :5000

# 检查依赖服务
sudo systemctl status postgresql redis
```

#### 数据库连接失败
```bash
# 测试数据库连接
psql -U astock -d astock_prod

# 检查数据库配置
sudo cat /etc/postgresql/15/main/postgresql.conf | grep listen
sudo cat /etc/postgresql/15/main/pg_hba.conf
```

#### 内存不足
```bash
# 查看内存使用
free -h
top

# 优化内存使用
# 1. 减少缓存大小
# 2. 增加swap
# 3. 使用轻量级数据库
```

### 2. 性能问题

#### API响应慢
```bash
# 使用curl测试响应时间
curl -o /dev/null -s -w '%{time_total}\n' http://localhost:5000/api/v1/market/latest

# 使用ab进行压力测试
ab -n 1000 -c 100 http://localhost:5000/api/v1/market/latest
```

#### 数据库查询慢
```sql
-- 查看慢查询
SELECT query, mean_time, calls 
FROM pg_stat_statements 
 ORDER BY mean_time DESC 
LIMIT 10;

-- 分析查询计划
EXPLAIN ANALYZE SELECT * FROM market_data WHERE code = '000001' AND date > '2026-01-01';
```

### 3. 日志分析

```bash
# 查看错误日志
grep -i error /var/astock/logs/app.log

# 查看慢查询日志
grep -i slow /var/astock/logs/app.log

# 使用grep过滤特定错误
grep "connection failed" /var/astock/logs/app.log
```

### 4. 应急处理

#### 服务崩溃恢复
```bash
# 重启服务
sudo systemctl restart astock

# 检查状态
sudo systemctl status astock

# 查看日志
sudo journalctl -u astock -f
```

#### 数据恢复
```bash
# 恢复最新备份
sudo systemctl stop astock
/opt/astock/scripts/restore.sh /backup/astock/backup_latest.tar.gz
sudo systemctl start astock
```

#### 紧急模式
```bash
# 进入紧急模式，只保留核心功能
export EMERGENCY_MODE=true
sudo systemctl restart astock
```

---

*本文档最后更新时间：2026年7月5日*