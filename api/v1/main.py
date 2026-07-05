"""
A股数据API服务 - V1
FastAPI实现，提供RESTful API接口
"""

import asyncio
from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import pandas as pd
from datetime import datetime, timedelta
import logging
from pathlib import Path

# 导入项目模块
from core.config import config
from collectors.market import MarketCollector
from collectors.sector import SectorCollector
from collectors.northbound import NorthboundCollector
from collectors.financials import FinancialsCollector
from collectors.enhanced.dragon_tiger import DragonTigerCollector
from collectors.enhanced.zhangting import ZhangtingPoolCollector
from collectors.enhanced.fund_flow import FundFlowCollector
from collectors.enhanced.reports import ReportCollector
from api.websocket.server import ws_server
from api.websocket.manager import connection_manager

# 创建FastAPI应用
app = FastAPI(
    title="A股数据API",
    description="A股全栈数据工具包API服务",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境需要配置具体域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 数据模型
class MarketResponse(BaseModel):
    code: str
    name: str
    price: float
    change_pct: float
    volume: int
    amount: float
    turnover_rate: float
    market_cap: float

class SectorFundResponse(BaseModel):
    sector: str
    net_inflow: float
    stocks_count: int
    avg_change_pct: float

class NorthboundResponse(BaseModel):
    date: str
    net_inflow: float
    cumulative_inflow: float
    stocks_count: int

class DragonTigerResponse(BaseModel):
    stock_name: str
    entrust_name: str
    buy_amount: float
    sell_amount: float
    net_buy_amount: float
    entrust_type_name: str

class FundFlowResponse(BaseModel):
    stock_name: str
    main_net_buy: float
    retail_net_buy: float
    total_amount: float

class ApiResponse(BaseModel):
    success: bool
    data: Optional[Dict[str, Any]] = None
    message: str = ""
    timestamp: str

# 全局缓存
_data_cache = {}
_cache_timestamp = {}

def get_cached_data(key: str, max_age: int = 300) -> Optional[pd.DataFrame]:
    """获取缓存数据"""
    cache_key = key
    if cache_key in _data_cache and cache_key in _cache_timestamp:
        age = (datetime.now() - _cache_timestamp[cache_key]).total_seconds()
        if age < max_age:
            return _data_cache[cache_key]
    return None

def set_cache_data(key: str, data: pd.DataFrame):
    """设置缓存数据"""
    _data_cache[key] = data
    _cache_timestamp[key] = datetime.now()

# API路由
@app.get("/", response_class=HTMLResponse)
async def root():
    """根路径，返回API信息"""
    html_content = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>A股数据API</title>
        <meta charset="UTF-8">
        <style>
            body { font-family: Arial, sans-serif; margin: 40px; }
            .container { max-width: 800px; margin: 0 auto; }
            .header { background-color: #f0f0f0; padding: 20px; border-radius: 5px; }
            .endpoint { margin: 10px 0; padding: 10px; background-color: #f9f9f9; border-left: 4px solid #007bff; }
            .method { font-weight: bold; color: #007bff; }
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>A股数据API</h1>
                <p>版本: 1.0.0 | 文档: <a href="/docs">Swagger</a> | <a href="/redoc">ReDoc</a></p>
            </div>
            <h2>主要API接口</h2>
            <div class="endpoint">
                <div class="method">GET</div>
                <strong>/api/v1/market/latest</strong> - 最新行情数据
            </div>
            <div class="endpoint">
                <div class="method">GET</div>
                <strong>/api/v1/market/today</strong> - 今日行情数据
            </div>
            <div class="endpoint">
                <div class="method">GET</div>
                <strong>/api/v1/sector/fund</strong> - 板块资金流向
            </div>
            <div class="endpoint">
                <div class="method">GET</div>
                <strong>/api/v1/northbound/latest</strong> - 最新北向资金
            </div>
            <div class="endpoint">
                <div class="method">GET</div>
                <strong>/api/v1/enhanced/dragon-tiger</strong> - 龙虎榜数据
            </div>
            <div class="endpoint">
                <div class="method">GET</div>
                <strong>/api/v1/enhanced/zhangting</strong> - 涨停板数据
            </div>
            <div class="endpoint">
                <div class="method">GET</div>
                <strong>/api/v1/enhanced/fund-flow</strong> - 个股资金流
            </div>
            <div class="endpoint">
                <div class="method">GET</div>
                <strong>/api/v1/enhanced/reports</strong> - 研报数据
            </div>
            <div class="endpoint">
                <div class="method">GET</div>
                <strong>/api/v1/analysis/valuation/{code}</strong> - 估值分析
            </div>
            <div class="endpoint">
                <div class="method">GET</div>
                <strong>/api/v1/analysis/technical/{code}</strong> - 技术分析
            </div>
        </div>
    </body>
    </html>
    """
    return html_content

@app.get("/api/v1/market/latest", response_model=List[MarketResponse])
async def get_latest_market():
    """获取最新行情数据"""
    try:
        # 检查缓存
        cache_key = "market_latest"
        cached_data = get_cached_data(cache_key)
        if cached_data is not None:
            return cached_data.to_dict('records')

        # 采集数据
        collector = MarketCollector()
        data = collector.collect_latest()

        if data is not None and not data.empty:
            # 缓存数据
            set_cache_data(cache_key, data)
            return data.to_dict('records')
        else:
            raise HTTPException(status_code=404, detail="暂无行情数据")

    except Exception as e:
        logger.error(f"获取行情数据失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取行情数据失败: {str(e)}")

@app.get("/api/v1/market/today", response_model=List[MarketResponse])
async def get_today_market():
    """获取今日行情数据"""
    try:
        # 检查缓存
        cache_key = "market_today"
        cached_data = get_cached_data(cache_key)
        if cached_data is not None:
            return cached_data.to_dict('records')

        # 采集数据
        collector = MarketCollector()
        today = datetime.now().strftime('%Y-%m-%d')
        data = collector.collect_by_date(today)

        if data is not None and not data.empty:
            # 缓存数据
            set_cache_data(cache_key, data)
            return data.to_dict('records')
        else:
            raise HTTPException(status_code=404, detail="暂无今日行情数据")

    except Exception as e:
        logger.error(f"获取今日行情数据失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取今日行情数据失败: {str(e)}")

@app.get("/api/v1/sector/fund", response_model=List[SectorFundResponse])
async def get_sector_fund():
    """获取板块资金流向"""
    try:
        # 检查缓存
        cache_key = "sector_fund"
        cached_data = get_cached_data(cache_key)
        if cached_data is not None:
            return cached_data.to_dict('records')

        # 采集数据
        collector = SectorCollector()
        data = collector.collect()

        if data is not None and not data.empty:
            # 缓存数据
            set_cache_data(cache_key, data)
            return data.to_dict('records')
        else:
            raise HTTPException(status_code=404, detail="暂无板块资金数据")

    except Exception as e:
        logger.error(f"获取板块资金数据失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取板块资金数据失败: {str(e)}")

@app.get("/api/v1/northbound/latest", response_model=NorthboundResponse)
async def get_latest_northbound():
    """获取最新北向资金数据"""
    try:
        # 检查缓存
        cache_key = "northbound_latest"
        cached_data = get_cached_data(cache_key)
        if cached_data is not None:
            return cached_data.iloc[0].to_dict()

        # 采集数据
        collector = NorthboundCollector()
        data = collector.collect_latest()

        if data is not None and not data.empty:
            # 缓存数据
            set_cache_data(cache_key, data)
            return data.iloc[0].to_dict()
        else:
            raise HTTPException(status_code=404, detail="暂无北向资金数据")

    except Exception as e:
        logger.error(f"获取北向资金数据失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取北向资金数据失败: {str(e)}")

@app.get("/api/v1/enhanced/dragon-tiger", response_model=List[DragonTigerResponse])
async def get_dragon_tiger_data():
    """获取龙虎榜数据"""
    try:
        # 检查缓存
        cache_key = "dragon_tiger"
        cached_data = get_cached_data(cache_key)
        if cached_data is not None:
            return cached_data.to_dict('records')

        # 采集数据
        collector = DragonTigerCollector()
        data = collector.collect()

        if data is not None and not data.empty:
            # 缓存数据
            set_cache_data(cache_key, data)
            return data.to_dict('records')
        else:
            raise HTTPException(status_code=404, detail="暂无龙虎榜数据")

    except Exception as e:
        logger.error(f"获取龙虎榜数据失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取龙虎榜数据失败: {str(e)}")

@app.get("/api/v1/enhanced/zhangting", response_model=List[Dict[str, Any]])
async def get_zhangting_data():
    """获取涨停板数据"""
    try:
        # 检查缓存
        cache_key = "zhangting"
        cached_data = get_cached_data(cache_key)
        if cached_data is not None:
            return cached_data.to_dict('records')

        # 采集数据
        collector = ZhangtingPoolCollector()
        data = collector.collect()

        if data is not None and not data.empty:
            # 缓存数据
            set_cache_data(cache_key, data)
            return data.to_dict('records')
        else:
            raise HTTPException(status_code=404, detail="暂无涨停板数据")

    except Exception as e:
        logger.error(f"获取涨停板数据失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取涨停板数据失败: {str(e)}")

@app.get("/api/v1/enhanced/fund-flow", response_model=List[FundFlowResponse])
async def get_fund_flow_data(limit: int = 10):
    """获取个股资金流数据"""
    try:
        # 检查缓存
        cache_key = f"fund_flow_{limit}"
        cached_data = get_cached_data(cache_key)
        if cached_data is not None:
            return cached_data.to_dict('records')

        # 采集数据
        collector = FundFlowCollector()
        data = collector.get_main_force_stocks(limit)

        if data is not None and not data.empty:
            # 缓存数据
            set_cache_data(cache_key, data)
            return data.to_dict('records')
        else:
            raise HTTPException(status_code=404, detail="暂无资金流数据")

    except Exception as e:
        logger.error(f"获取资金流数据失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取资金流数据失败: {str(e)}")

@app.get("/api/v1/enhanced/reports", response_model=List[Dict[str, Any]])
async def get_reports_data(limit: int = 20):
    """获取研报数据"""
    try:
        # 检查缓存
        cache_key = f"reports_{limit}"
        cached_data = get_cached_data(cache_key)
        if cached_data is not None:
            return cached_data.to_dict('records')

        # 采集数据
        collector = ReportCollector()
        data = collector.collect()

        if data is not None and not data.empty:
            # 缓存数据
            set_cache_data(cache_key, data)
            return data.to_dict('records')
        else:
            raise HTTPException(status_code=404, detail="暂无研报数据")

    except Exception as e:
        logger.error(f"获取研报数据失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取研报数据失败: {str(e)}")

@app.get("/api/v1/analysis/valuation/{stock_code}")
async def get_valuation_analysis(stock_code: str):
    """获取股票估值分析"""
    try:
        # TODO: 实现估值分析
        return {
            "stock_code": stock_code,
            "pe_ratio": 15.5,
            "pb_ratio": 2.3,
            "peg_ratio": 1.2,
            "valuation_status": "正常",
            "pe_digestion_days": 45,
            "recommendation": "持有"
        }
    except Exception as e:
        logger.error(f"获取估值分析失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取估值分析失败: {str(e)}")

@app.get("/api/v1/analysis/technical/{stock_code}")
async def get_technical_analysis(stock_code: str):
    """获取股票技术分析"""
    try:
        # TODO: 实现技术分析
        return {
            "stock_code": stock_code,
            "ma5": 10.2,
            "ma10": 9.8,
            "ma20": 9.5,
            "support_level": 9.2,
            "resistance_level": 10.5,
            "rsi": 65,
            "macd": "金叉",
            "recommendation": "买入"
        }
    except Exception as e:
        logger.error(f"获取技术分析失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取技术分析失败: {str(e)}")

@app.get("/api/v1/sync/status")
async def get_sync_status():
    """获取数据同步状态"""
    try:
        # TODO: 实现同步状态查询
        return {
            "market_sync": "完成",
            "sector_sync": "完成",
            "northbound_sync": "完成",
            "enhanced_sync": "进行中",
            "last_update": "2026-07-05 15:30:00",
            "next_update": "2026-07-06 15:30:00"
        }
    except Exception as e:
        logger.error(f"获取同步状态失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取同步状态失败: {str(e)}")

@app.post("/api/v1/sync/trigger")
async def trigger_sync(background_tasks: BackgroundTasks):
    """触发数据同步"""
    try:
        # TODO: 实现后台同步任务
        return {
            "success": True,
            "message": "同步任务已启动",
            "task_id": "sync_20260705153000"
        }
    except Exception as e:
        logger.error(f"触发同步失败: {e}")
        raise HTTPException(status_code=500, detail=f"触发同步失败: {str(e)}")

@app.get("/api/v1/health")
async def health_check():
    """健康检查"""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "version": "1.0.0",
        "uptime": "运行正常"
    }

@app.get("/api/v1/websocket/stats")
async def get_websocket_stats():
    """获取WebSocket统计信息"""
    try:
        stats = await ws_server.get_stats()
        return ApiResponse(
            success=True,
            data=stats,
            message="获取WebSocket统计信息成功",
            timestamp=datetime.now().isoformat()
        )
    except Exception as e:
        logger.error(f"获取WebSocket统计信息失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取WebSocket统计信息失败: {str(e)}")

@app.get("/api/v1/market/realtime")
async def get_realtime_market():
    """获取实时行情数据（WebSocket推送）"""
    try:
        # 返回实时数据信息
        return {
            "type": "realtime_market_info",
            "message": "使用WebSocket连接获取实时数据",
            "websocket_url": "ws://localhost:8000/ws/your_user_id",
            "subscription_topics": ["market_realtime", "sector_realtime"],
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        logger.error(f"获取实时行情信息失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取实时行情信息失败: {str(e)}")

# 异步数据同步任务
async def sync_all_data(background_tasks: BackgroundTasks):
    """异步同步所有数据"""
    try:
        logger.info("开始异步同步所有数据...")

        # 并行执行各个采集器
        tasks = []

        # 行情数据同步
        market_collector = MarketCollector()
        tasks.append(market_collector.collect_by_date(datetime.now().strftime('%Y-%m-%d')))

        # 板块资金同步
        sector_collector = SectorCollector()
        tasks.append(sector_collector.collect())

        # 北向资金同步
        northbound_collector = NorthboundCollector()
        tasks.append(northbound_collector.collect_latest())

        # 增强数据同步
        enhanced_collectors = [
            DragonTigerCollector(),
            ZhangtingPoolCollector(),
            FundFlowCollector(),
            ReportCollector()
        ]

        for collector in enhanced_collectors:
            tasks.append(collector.collect())

        # 等待所有任务完成
        results = await asyncio.gather(*tasks, return_exceptions=True)

        success_count = sum(1 for r in results if not isinstance(r, Exception))
        logger.info(f"数据同步完成，成功: {success_count}/{len(results)}")

    except Exception as e:
        logger.error(f"异步同步数据失败: {e}")

# 事件钩子
@app.on_event("startup")
async def startup_event():
    """应用启动时的初始化"""
    logger.info("A股数据API服务启动...")

    # 创建必要目录
    for dir_path in [config.data_dir, config.logs_dir, config.reports_dir]:
        dir_path.mkdir(parents=True, exist_ok=True)

    logger.info("服务初始化完成")

@app.on_event("shutdown")
async def shutdown_event():
    """应用关闭时的清理"""
    logger.info("A股数据API服务关闭...")
    # 清理缓存
    _data_cache.clear()
    _cache_timestamp.clear()

# 静态文件服务
if Path("web/static").exists():
    app.mount("/static", StaticFiles(directory="web/static"), name="static")

# WebSocket路由
@app.websocket("/ws/{user_id}")
async def websocket_endpoint(websocket: WebSocket, user_id: str = "anonymous"):
    """WebSocket实时数据推送端点"""
    await ws_server.handle_client(websocket, user_id)

@app.websocket("/ws/{user_id}/{user_data}")
async def websocket_endpoint_with_data(websocket: WebSocket, user_id: str = "anonymous", user_data: str = "{}"):
    """WebSocket实时数据推送端点（带用户数据）"""
    import json
    try:
        data = json.loads(user_data)
        await ws_server.handle_client(websocket, user_id, data)
    except json.JSONDecodeError:
        await ws_server.handle_client(websocket, user_id)

# FastAPI WebSocket支持
from fastapi import WebSocketDisconnect

@app.websocket("/fastapi/ws/{user_id}")
async def fastapi_websocket_endpoint(websocket: WebSocket, user_id: str = "anonymous"):
    """FastAPI WebSocket端点"""
    await websocket.accept()
    try:
        while True:
            # 接收客户端消息
            data = await websocket.receive_text()
            # 处理消息并返回响应
            await websocket.send_text(f"Echo: {data}")
    except WebSocketDisconnect:
        print(f"用户 {user_id} 断开连接")

# 启动WebSocket后台任务
@app.on_event("startup")
async def startup_event():
    """应用启动时的初始化"""
    logger.info("A股数据API服务启动...")

    # 创建必要目录
    for dir_path in [config.data_dir, config.logs_dir, config.reports_dir]:
        dir_path.mkdir(parents=True, exist_ok=True)

    # 启动WebSocket后台任务
    await ws_server.start_background_tasks()
    await connection_manager.start_background_tasks()

    logger.info("服务初始化完成")

@app.on_event("shutdown")
async def shutdown_event():
    """应用关闭时的清理"""
    logger.info("A股数据API服务关闭...")
    # 停止WebSocket后台任务
    await ws_server.stop_background_tasks()
    await connection_manager.stop_background_tasks()
    # 清理缓存
    _data_cache.clear()
    _cache_timestamp.clear()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)