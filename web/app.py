"""
A股数据Web界面 - Flask实现
提供数据可视化仪表板和用户界面
"""

from flask import Flask, render_template, jsonify, request, send_from_directory
from flask_cors import CORS
import pandas as pd
import json
from datetime import datetime, timedelta
import logging
from pathlib import Path
import os

# 导入项目模块
from core.config import config
from collectors.market import MarketCollector
from collectors.sector import SectorCollector
from collectors.northbound import NorthboundCollector
from collectors.enhanced.dragon_tiger import DragonTigerCollector
from collectors.enhanced.zhangting import ZhangtingPoolCollector
from collectors.enhanced.fund_flow import FundFlowCollector
from collectors.enhanced.reports import ReportCollector

# 创建Flask应用
app = Flask(
    __name__,
    static_folder='static',
    template_folder='templates'
)

# 配置CORS
CORS(app)

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 全局缓存
_cache = {}
_cache_timeout = 300  # 5分钟缓存

def get_cached_data(key: str):
    """获取缓存数据"""
    if key in _cache:
        data, timestamp = _cache[key]
        if (datetime.now() - timestamp).total_seconds() < _cache_timeout:
            return data
        else:
            del _cache[key]
    return None

def set_cache_data(key: str, data):
    """设置缓存数据"""
    _cache[key] = (data, datetime.now())

# 创建模板目录和静态文件目录
def create_directories():
    """创建必要的目录"""
    os.makedirs('web/templates', exist_ok=True)
    os.makedirs('web/static/css', exist_ok=True)
    os.makedirs('web/static/js', exist_ok=True)
    os.makedirs('web/static/images', exist_ok=True)

# 创建基础模板
def create_base_template():
    """创建基础HTML模板"""
    template_content = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ title }}</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    <link href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.0/font/bootstrap-icons.css" rel="stylesheet">
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        :root {
            --primary-color: #2563eb;
            --secondary-color: #64748b;
            --success-color: #16a34a;
            --danger-color: #dc2626;
            --warning-color: #f59e0b;
            --info-color: #0891b2;
        }

        .navbar-brand {
            font-weight: bold;
            color: var(--primary-color) !important;
        }

        .card {
            border: none;
            box-shadow: 0 0.125rem 0.25rem rgba(0, 0, 0, 0.075);
            margin-bottom: 1rem;
        }

        .card-header {
            background-color: #f8f9fa;
            border-bottom: 1px solid #dee2e6;
            font-weight: 600;
        }

        .stock-up {
            color: var(--success-color);
        }

        .stock-down {
            color: var(--danger-color);
        }

        .metric-card {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border-radius: 10px;
        }

        .metric-card .card-body {
            padding: 1.5rem;
        }

        .metric-value {
            font-size: 2rem;
            font-weight: bold;
            margin-bottom: 0.5rem;
        }

        .metric-label {
            font-size: 0.875rem;
            opacity: 0.9;
        }

        .navbar {
            box-shadow: 0 2px 4px rgba(0,0,0,.1);
        }

        .loading {
            display: none;
            text-align: center;
            padding: 20px;
        }

        .footer {
            background-color: #f8f9fa;
            padding: 20px 0;
            margin-top: 40px;
        }
    </style>
</head>
<body>
    <!-- 导航栏 -->
    <nav class="navbar navbar-expand-lg navbar-light bg-white sticky-top">
        <div class="container">
            <a class="navbar-brand" href="/">
                <i class="bi bi-graph-up"></i> A股数据工具包
            </a>
            <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#navbarNav">
                <span class="navbar-toggler-icon"></span>
            </button>
            <div class="collapse navbar-collapse" id="navbarNav">
                <ul class="navbar-nav me-auto">
                    <li class="nav-item">
                        <a class="nav-link" href="/">首页</a>
                    </li>
                    <li class="nav-item">
                        <a class="nav-link" href="/market">行情数据</a>
                    </li>
                    <li class="nav-item">
                        <a class="nav-link" href="/sector">板块资金</a>
                    </li>
                    <li class="nav-item">
                        <a class="nav-link" href="/northbound">北向资金</a>
                    </li>
                    <li class="nav-item">
                        <a class="nav-link" href="/enhanced">增强数据</a>
                    </li>
                    <li class="nav-item">
                        <a class="nav-link" href="/analysis">分析工具</a>
                    </li>
                </ul>
                <div class="navbar-nav">
                    <span class="navbar-text">
                        最后更新: <span id="lastUpdate">-</span>
                    </span>
                </div>
            </div>
        </div>
    </nav>

    <!-- 主内容区 -->
    <main class="container mt-4">
        {% block content %}{% endblock %}
    </main>

    <!-- 页脚 -->
    <footer class="footer">
        <div class="container text-center">
            <p class="text-muted mb-0">
                © 2026 A股全栈数据工具包 | 数据更新于: <span id="footerUpdate">-</span>
            </p>
        </div>
    </footer>

    <!-- Bootstrap JS -->
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js"></script>

    <!-- 自定义JS -->
    <script>
        // 更新时间显示
        function updateTime() {
            const now = new Date();
            const timeString = now.toLocaleString('zh-CN');
            document.getElementById('lastUpdate').textContent = timeString;
            document.getElementById('footerUpdate').textContent = timeString;
        }

        // 页面加载时更新时间
        document.addEventListener('DOMContentLoaded', updateTime);

        // 每秒更新时间
        setInterval(updateTime, 1000);

        // 通用的数据加载函数
        function loadApiData(url, callback) {
            fetch(url)
                .then(response => response.json())
                .then(data => callback(data))
                .catch(error => console.error('加载数据失败:', error));
        }

        // 显示加载状态
        function showLoading(elementId) {
            document.getElementById(elementId).style.display = 'block';
        }

        // 隐藏加载状态
        function hideLoading(elementId) {
            document.getElementById(elementId).style.display = 'none';
        }
    </script>

    {% block scripts %}{% endblock %}
</body>
</html>
"""
    with open('web/templates/base.html', 'w', encoding='utf-8') as f:
        f.write(template_content)

# 创建首页模板
def create_index_template():
    """创建首页模板"""
    template_content = """
{% extends "base.html" %}

{% block content %}
<div class="row">
    <div class="col-12">
        <div class="jumbotron bg-primary text-white p-5 rounded mb-4">
            <h1 class="display-4">A股全栈数据工具包</h1>
            <p class="lead">全面、实时、精准的A股市场数据平台</p>
            <hr class="my-4">
            <p>提供行情、板块资金、北向资金、龙虎榜、涨停板等全方位数据服务</p>
        </div>
    </div>
</div>

<!-- 关键指标 -->
<div class="row mb-4">
    <div class="col-md-3">
        <div class="card metric-card">
            <div class="card-body text-center">
                <div class="metric-value" id="totalStocks">-</div>
                <div class="metric-label">股票总数</div>
            </div>
        </div>
    </div>
    <div class="col-md-3">
        <div class="card metric-card">
            <div class="card-body text-center">
                <div class="metric-value" id="marketCap">-</div>
                <div class="metric-label">总市值(万亿)</div>
            </div>
        </div>
    </div>
    <div class="col-md-3">
        <div class="card metric-card">
            <div class="card-body text-center">
                <div class="metric-value" id="netInflow">-</div>
                <div class="metric-label">北向净流入(亿)</div>
            </div>
        </div>
    </div>
    <div class="col-md-3">
        <div class="card metric-card">
            <div class="card-body text-center">
                <div class="metric-value" id="limitCount">-</div>
                <div class="metric-label">涨停数量</div>
            </div>
        </div>
    </div>
</div>

<!-- 数据概览 -->
<div class="row">
    <div class="col-md-6">
        <div class="card">
            <div class="card-header">
                <i class="bi bi-graph-up"></i> 市场概览
            </div>
            <div class="card-body">
                <canvas id="marketChart" width="400" height="200"></canvas>
            </div>
        </div>
    </div>
    <div class="col-md-6">
        <div class="card">
            <div class="card-header">
                <i class="bi bi-currency-exchange"></i> 板块资金流向
            </div>
            <div class="card-body">
                <canvas id="sectorChart" width="400" height="200"></canvas>
            </div>
        </div>
    </div>
</div>

<!-- 热门股票 -->
<div class="row mt-4">
    <div class="col-12">
        <div class="card">
            <div class="card-header">
                <i class="bi bi-fire"></i> 今日热门股票
            </div>
            <div class="card-body">
                <div class="table-responsive">
                    <table class="table table-striped">
                        <thead>
                            <tr>
                                <th>代码</th>
                                <th>名称</th>
                                <th>价格</th>
                                <th>涨跌幅</th>
                                <th>成交量</th>
                                <th>成交额</th>
                                <th>换手率</th>
                            </tr>
                        </thead>
                        <tbody id="hotStocksTable">
                            <tr>
                                <td colspan="7" class="text-center">加载中...</td>
                            </tr>
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
    </div>
</div>

<!-- 龙虎榜 -->
<div class="row mt-4">
    <div class="col-md-6">
        <div class="card">
            <div class="card-header">
                <i class="bi bi-trophy"></i> 今日龙虎榜
            </div>
            <div class="card-body">
                <div class="table-responsive">
                    <table class="table table-striped">
                        <thead>
                            <tr>
                                <th>股票名称</th>
                                <th>营业部</th>
                                <th>买入额</th>
                                <th>卖出额</th>
                                <th>净买入</th>
                            </tr>
                        </thead>
                        <tbody id="dragonTigerTable">
                            <tr>
                                <td colspan="5" class="text-center">加载中...</td>
                            </tr>
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
    </div>

    <div class="col-md-6">
        <div class="card">
            <div class="card-header">
                <i class="bi bi-lightning"></i> 涨停板
            </div>
            <div class="card-body">
                <div class="table-responsive">
                    <table class="table table-striped">
                        <thead>
                            <tr>
                                <th>股票名称</th>
                                <th>涨幅</th>
                                <th>换手率</th>
                                <th>成交额</th>
                                <th>所属板块</th>
                            </tr>
                        </thead>
                        <tbody id="zhangtingTable">
                            <tr>
                                <td colspan="5" class="text-center">加载中...</td>
                            </tr>
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
    </div>
</div>
{% endblock %}

{% block scripts %}
<script>
    // 页面加载时获取数据
    document.addEventListener('DOMContentLoaded', function() {
        // 获取关键指标
        loadApiData('/api/v1/market/today', function(data) {
            if (data && data.length > 0) {
                document.getElementById('totalStocks').textContent = data.length;

                // 计算总市值
                let totalMarketCap = 0;
                data.forEach(stock => {
                    totalMarketCap += stock.market_cap || 0;
                });
                document.getElementById('marketCap').textContent = (totalMarketCap / 10000).toFixed(2);
            }
        });

        // 获取北向资金
        loadApiData('/api/v1/northbound/latest', function(data) {
            if (data) {
                document.getElementById('netInflow').textContent = data.net_inflow?.toFixed(2) || '0';
            }
        });

        // 获取涨停数量
        loadApiData('/api/v1/enhanced/zhangting', function(data) {
            if (data) {
                document.getElementById('limitCount').textContent = data.length;
            }
        });

        // 加载热门股票
        loadApiData('/api/v1/market/latest', function(data) {
            const tbody = document.getElementById('hotStocksTable');
            tbody.innerHTML = '';

            if (data && data.length > 0) {
                // 取前10只股票
                data.slice(0, 10).forEach(stock => {
                    const row = document.createElement('tr');
                    const changeClass = stock.change_pct > 0 ? 'stock-up' :
                                      stock.change_pct < 0 ? 'stock-down' : '';
                    const changeIcon = stock.change_pct > 0 ? '↑' :
                                      stock.change_pct < 0 ? '↓' : '→';

                    row.innerHTML = `
                        <td>${stock.code}</td>
                        <td>${stock.name}</td>
                        <td>¥${stock.price?.toFixed(2) || '0.00'}</td>
                        <td class="${changeClass}">
                            ${changeIcon} ${stock.change_pct?.toFixed(2) || '0.00'}%
                        </td>
                        <td>${(stock.volume / 10000).toFixed(1)}万</td>
                        <td>${(stock.amount / 100000000).toFixed(2)}亿</td>
                        <td>${stock.turnover_rate?.toFixed(2) || '0.00'}%</td>
                    `;
                    tbody.appendChild(row);
                });
            } else {
                tbody.innerHTML = '<tr><td colspan="7" class="text-center">暂无数据</td></tr>';
            }
        });

        // 加载龙虎榜
        loadApiData('/api/v1/enhanced/dragon-tiger', function(data) {
            const tbody = document.getElementById('dragonTigerTable');
            tbody.innerHTML = '';

            if (data && data.length > 0) {
                data.forEach(item => {
                    const row = document.createElement('tr');
                    row.innerHTML = `
                        <td>${item.stock_name}</td>
                        <td>${item.entrust_name}</td>
                        <td>¥${item.buy_amount?.toLocaleString() || '0'}</td>
                        <td>¥${item.sell_amount?.toLocaleString() || '0'}</td>
                        <td class="${item.net_buy_amount > 0 ? 'stock-up' : 'stock-down'}">
                            ¥${item.net_buy_amount?.toLocaleString() || '0'}
                        </td>
                    `;
                    tbody.appendChild(row);
                });
            } else {
                tbody.innerHTML = '<tr><td colspan="5" class="text-center">暂无数据</td></tr>';
            }
        });

        // 加载涨停板
        loadApiData('/api/v1/enhanced/zhangting', function(data) {
            const tbody = document.getElementById('zhangtingTable');
            tbody.innerHTML = '';

            if (data && data.length > 0) {
                data.slice(0, 10).forEach(item => {
                    const row = document.createElement('tr');
                    row.innerHTML = `
                        <td>${item.name}</td>
                        <td class="stock-up">+${item.limit_pct || 0}%</td>
                        <td>${item.turnover_rate?.toFixed(2) || '0.00'}%</td>
                        <td>${(item.amount / 100000000).toFixed(2)}亿</td>
                        <td>${item.sector || '-'}</td>
                    `;
                    tbody.appendChild(row);
                });
            } else {
                tbody.innerHTML = '<tr><td colspan="5" class="text-center">暂无数据</td></tr>';
            }
        });
    });
</script>
{% endblock %}
"""
    with open('web/templates/index.html', 'w', encoding='utf-8') as f:
        f.write(template_content)

# 创建路由页面模板
def create_route_templates():
    """创建各个路由页面的模板"""
    # 行情页面
    market_template = """
{% extends "base.html" %}

{% block content %}
<div class="row">
    <div class="col-12">
        <h2><i class="bi bi-graph-up"></i> 行情数据</h2>
    </div>
</div>

<div class="row">
    <div class="col-12">
        <div class="card">
            <div class="card-header">
                <i class="bi bi-table"></i> 实时行情
                <button class="btn btn-sm btn-primary float-end" onclick="refreshData()">
                    <i class="bi bi-arrow-clockwise"></i> 刷新
                </button>
            </div>
            <div class="card-body">
                <div class="table-responsive">
                    <table class="table table-striped" id="marketTable">
                        <thead>
                            <tr>
                                <th>代码</th>
                                <th>名称</th>
                                <th>价格</th>
                                <th>涨跌幅</th>
                                <th>成交量</th>
                                <th>成交额</th>
                                <th>换手率</th>
                                <th>总市值</th>
                            </tr>
                        </thead>
                        <tbody>
                            <tr>
                                <td colspan="8" class="text-center">加载中...</td>
                            </tr>
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
    </div>
</div>
{% endblock %}

{% block scripts %}
<script>
    function refreshData() {
        location.reload();
    }

    function loadMarketData() {
        loadApiData('/api/v1/market/latest', function(data) {
            const tbody = document.getElementById('marketTable').getElementsByTagName('tbody')[0];
            tbody.innerHTML = '';

            if (data && data.length > 0) {
                data.forEach(stock => {
                    const row = document.createElement('tr');
                    const changeClass = stock.change_pct > 0 ? 'stock-up' :
                                      stock.change_pct < 0 ? 'stock-down' : '';
                    const changeIcon = stock.change_pct > 0 ? '↑' :
                                      stock.change_pct < 0 ? '↓' : '→';

                    row.innerHTML = `
                        <td>${stock.code}</td>
                        <td>${stock.name}</td>
                        <td>¥${stock.price?.toFixed(2) || '0.00'}</td>
                        <td class="${changeClass}">
                            ${changeIcon} ${stock.change_pct?.toFixed(2) || '0.00'}%
                        </td>
                        <td>${(stock.volume / 10000).toFixed(1)}万</td>
                        <td>${(stock.amount / 100000000).toFixed(2)}亿</td>
                        <td>${stock.turnover_rate?.toFixed(2) || '0.00'}%</td>
                        <td>${(stock.market_cap / 100000000).toFixed(2)}亿</td>
                    `;
                    tbody.appendChild(row);
                });
            } else {
                tbody.innerHTML = '<tr><td colspan="8" class="text-center">暂无数据</td></tr>';
            }
        });
    }

    document.addEventListener('DOMContentLoaded', loadMarketData);
</script>
{% endblock %}
"""

    with open('web/templates/market.html', 'w', encoding='utf-8') as f:
        f.write(market_template)

# Flask路由
@app.route('/')
def index():
    """首页"""
    return render_template('index.html')

@app.route('/market')
def market():
    """行情数据页面"""
    return render_template('market.html')

@app.route('/sector')
def sector():
    """板块资金页面"""
    return render_template('sector.html')

@app.route('/northbound')
def northbound():
    """北向资金页面"""
    return render_template('northbound.html')

@app.route('/enhanced')
def enhanced():
    """增强数据页面"""
    return render_template('enhanced.html')

@app.route('/analysis')
def analysis():
    """分析工具页面"""
    return render_template('analysis.html')

# API路由
@app.route('/api/v1/market/latest')
def api_market_latest():
    """获取最新行情数据API"""
    try:
        # 检查缓存
        cached_data = get_cached_data('market_latest')
        if cached_data:
            return jsonify(cached_data.to_dict('records'))

        # 采集数据
        collector = MarketCollector()
        data = collector.collect_latest()

        if data is not None and not data.empty:
            # 缓存数据
            set_cache_data('market_latest', data)
            return jsonify(data.to_dict('records'))
        else:
            return jsonify({"error": "暂无行情数据"}), 404

    except Exception as e:
        logger.error(f"获取行情数据失败: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/v1/market/today')
def api_market_today():
    """获取今日行情数据API"""
    try:
        # 检查缓存
        cached_data = get_cached_data('market_today')
        if cached_data:
            return jsonify(cached_data.to_dict('records'))

        # 采集数据
        collector = MarketCollector()
        today = datetime.now().strftime('%Y-%m-%d')
        data = collector.collect_by_date(today)

        if data is not None and not data.empty:
            # 缓存数据
            set_cache_data('market_today', data)
            return jsonify(data.to_dict('records'))
        else:
            return jsonify({"error": "暂无今日行情数据"}), 404

    except Exception as e:
        logger.error(f"获取今日行情数据失败: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/v1/sector/fund')
def api_sector_fund():
    """获取板块资金流向API"""
    try:
        # 检查缓存
        cached_data = get_cached_data('sector_fund')
        if cached_data:
            return jsonify(cached_data.to_dict('records'))

        # 采集数据
        collector = SectorCollector()
        data = collector.collect()

        if data is not None and not data.empty:
            # 缓存数据
            set_cache_data('sector_fund', data)
            return jsonify(data.to_dict('records'))
        else:
            return jsonify({"error": "暂无板块资金数据"}), 404

    except Exception as e:
        logger.error(f"获取板块资金数据失败: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/v1/northbound/latest')
def api_northbound_latest():
    """获取最新北向资金API"""
    try:
        # 检查缓存
        cached_data = get_cached_data('northbound_latest')
        if cached_data:
            return jsonify(cached_data.iloc[0].to_dict())

        # 采集数据
        collector = NorthboundCollector()
        data = collector.collect_latest()

        if data is not None and not data.empty:
            # 缓存数据
            set_cache_data('northbound_latest', data)
            return jsonify(data.iloc[0].to_dict())
        else:
            return jsonify({"error": "暂无北向资金数据"}), 404

    except Exception as e:
        logger.error(f"获取北向资金数据失败: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/v1/enhanced/dragon-tiger')
def api_dragon_tiger():
    """获取龙虎榜数据API"""
    try:
        # 检查缓存
        cached_data = get_cached_data('dragon_tiger')
        if cached_data:
            return jsonify(cached_data.to_dict('records'))

        # 采集数据
        collector = DragonTigerCollector()
        data = collector.collect()

        if data is not None and not data.empty:
            # 缓存数据
            set_cache_data('dragon_tiger', data)
            return jsonify(data.to_dict('records'))
        else:
            return jsonify({"error": "暂无龙虎榜数据"}), 404

    except Exception as e:
        logger.error(f"获取龙虎榜数据失败: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/v1/enhanced/zhangting')
def api_zhangting():
    """获取涨停板数据API"""
    try:
        # 检查缓存
        cached_data = get_cached_data('zhangting')
        if cached_data:
            return jsonify(cached_data.to_dict('records'))

        # 采集数据
        collector = ZhangtingPoolCollector()
        data = collector.collect()

        if data is not None and not data.empty:
            # 缓存数据
            set_cache_data('zhangting', data)
            return jsonify(data.to_dict('records'))
        else:
            return jsonify({"error": "暂无涨停板数据"}), 404

    except Exception as e:
        logger.error(f"获取涨停板数据失败: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/v1/enhanced/fund-flow')
def api_fund_flow():
    """获取个股资金流API"""
    try:
        limit = request.args.get('limit', 10, type=int)

        # 检查缓存
        cache_key = f'fund_flow_{limit}'
        cached_data = get_cached_data(cache_key)
        if cached_data:
            return jsonify(cached_data.to_dict('records'))

        # 采集数据
        collector = FundFlowCollector()
        data = collector.get_main_force_stocks(limit)

        if data is not None and not data.empty:
            # 缓存数据
            set_cache_data(cache_key, data)
            return jsonify(data.to_dict('records'))
        else:
            return jsonify({"error": "暂无资金流数据"}), 404

    except Exception as e:
        logger.error(f"获取资金流数据失败: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/v1/enhanced/reports')
def api_reports():
    """获取研报数据API"""
    try:
        limit = request.args.get('limit', 20, type=int)

        # 检查缓存
        cache_key = f'reports_{limit}'
        cached_data = get_cached_data(cache_key)
        if cached_data:
            return jsonify(cached_data.to_dict('records'))

        # 采集数据
        collector = ReportCollector()
        data = collector.collect()

        if data is not None and not data.empty:
            # 缓存数据
            set_cache_data(cache_key, data)
            return jsonify(data.to_dict('records'))
        else:
            return jsonify({"error": "暂无研报数据"}), 404

    except Exception as e:
        logger.error(f"获取研报数据失败: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/health')
def health_check():
    """健康检查"""
    return jsonify({
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "version": "1.0.0"
    })

# 静态文件路由
@app.route('/static/<path:filename>')
def static_files(filename):
    return send_from_directory('web/static', filename)

# 主函数
def main():
    # 创建必要的目录和模板
    create_directories()
    create_base_template()
    create_index_template()
    create_route_templates()

    # 启动Flask应用
    app.run(host='0.0.0.0', port=5000, debug=True)

if __name__ == '__main__':
    main()