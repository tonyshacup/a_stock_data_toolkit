"""
WebSocket服务器
支持实时数据推送、用户订阅管理、消息队列等功能
"""

import asyncio
import json
import logging
from typing import Dict, List, Set, Optional, Any
from datetime import datetime
from fastapi import WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from core.config import config
from core.database import get_db
from services.sync import SyncService
from analyzers.technical import TechnicalAnalyzer
from analyzers.valuation import ValuationAnalyzer

logger = logging.getLogger(__name__)


class ConnectionManager:
    """WebSocket连接管理器"""

    def __init__(self):
        # 活跃连接字典：user_id -> Set[WebSocket]
        self.active_connections: Dict[str, Set[WebSocket]] = {}
        # 订阅字典：user_id -> Set[topic]
        self.subscriptions: Dict[str, Set[str]] = {}
        # 用户信息字典：user_id -> Dict
        self.user_info: Dict[str, Dict] = {}

    async def connect(self, websocket: WebSocket, user_id: str, user_data: Dict = None):
        """接受新的WebSocket连接"""
        await websocket.accept()

        if user_id not in self.active_connections:
            self.active_connections[user_id] = set()
            self.subscriptions[user_id] = set()

        self.active_connections[user_id].add(websocket)
        self.subscriptions[user_id].update(user_data.get('subscriptions', []) if user_data else set())
        self.user_info[user_id] = user_data or {}

        logger.info(f"用户 {user_id} 连接成功，当前连接数: {len(self.active_connections)}")

        # 发送欢迎消息
        await self.send_personal_message({
            "type": "connection_established",
            "message": "连接已建立",
            "timestamp": datetime.now().isoformat(),
            "user_id": user_id
        }, websocket)

        # 发送订阅状态
        await self.send_subscription_status(user_id)

    def disconnect(self, websocket: WebSocket, user_id: str):
        """断开WebSocket连接"""
        if user_id in self.active_connections:
            self.active_connections[user_id].discard(websocket)

            # 如果该用户没有其他连接，清理数据
            if not self.active_connections[user_id]:
                del self.active_connections[user_id]
                if user_id in self.subscriptions:
                    del self.subscriptions[user_id]
                if user_id in self.user_info:
                    del self.user_info[user_id]

            logger.info(f"用户 {user_id} 断开连接，剩余连接数: {len(self.active_connections)}")

    async def send_personal_message(self, message: Dict, websocket: WebSocket):
        """向单个连接发送消息"""
        try:
            await websocket.send_text(json.dumps(message, ensure_ascii=False))
        except Exception as e:
            logger.error(f"发送个人消息失败: {e}")

    async def send_to_user(self, user_id: str, message: Dict):
        """向用户的所有连接发送消息"""
        if user_id in self.active_connections:
            disconnected = []
            for websocket in self.active_connections[user_id]:
                try:
                    await websocket.send_text(json.dumps(message, ensure_ascii=False))
                except Exception as e:
                    logger.error(f"发送用户消息失败: {e}")
                    disconnected.append(websocket)

            # 清理断开的连接
            for websocket in disconnected:
                self.active_connections[user_id].discard(websocket)

    async def broadcast(self, message: Dict, exclude_user: str = None):
        """广播消息给所有用户"""
        for user_id, connections in self.active_connections.items():
            if exclude_user and user_id == exclude_user:
                continue

            disconnected = []
            for websocket in connections:
                try:
                    await websocket.send_text(json.dumps(message, ensure_ascii=False))
                except Exception as e:
                    logger.error(f"广播消息失败: {e}")
                    disconnected.append(websocket)

            # 清理断开的连接
            for websocket in disconnected:
                connections.discard(websocket)

    async def subscribe(self, user_id: str, topic: str):
        """用户订阅主题"""
        if user_id in self.subscriptions:
            self.subscriptions[user_id].add(topic)
            logger.info(f"用户 {user_id} 订阅主题: {topic}")

            # 发送订阅确认
            await self.send_to_user(user_id, {
                "type": "subscription_confirmed",
                "topic": topic,
                "timestamp": datetime.now().isoformat()
            })

    async def unsubscribe(self, user_id: str, topic: str):
        """用户取消订阅主题"""
        if user_id in self.subscriptions:
            self.subscriptions[user_id].discard(topic)
            logger.info(f"用户 {user_id} 取消订阅主题: {topic}")

            # 发送取消订阅确认
            await self.send_to_user(user_id, {
                "type": "unsubscription_confirmed",
                "topic": topic,
                "timestamp": datetime.now().isoformat()
            })

    async def send_subscription_status(self, user_id: str):
        """发送用户订阅状态"""
        if user_id in self.subscriptions:
            await self.send_to_user(user_id, {
                "type": "subscription_status",
                "subscriptions": list(self.subscriptions[user_id]),
                "timestamp": datetime.now().isoformat()
            })

    async def get_connection_stats(self) -> Dict:
        """获取连接统计信息"""
        total_connections = sum(len(connections) for connections in self.active_connections.values())
        total_users = len(self.active_connections)

        # 统计各主题订阅数
        topic_counts = {}
        for subscriptions in self.subscriptions.values():
            for topic in subscriptions:
                topic_counts[topic] = topic_counts.get(topic, 0) + 1

        return {
            "total_connections": total_connections,
            "total_users": total_users,
            "topic_subscriptions": topic_counts,
            "active_users": list(self.active_connections.keys())
        }


class MarketDataHandler:
    """市场数据处理器"""

    def __init__(self, connection_manager: ConnectionManager):
        self.connection_manager = connection_manager
        self.sync_service = SyncService()
        self.technical_analyzer = TechnicalAnalyzer()
        self.valuation_analyzer = ValuationAnalyzer()

    async def handle_market_data_request(self, user_id: str, data: Dict):
        """处理市场数据请求"""
        try:
            # 获取最新的市场数据
            market_data = await self.sync_service.get_latest_market_data()

            # 如果请求特定股票代码
            stock_code = data.get('stock_code')
            if stock_code:
                # 过滤特定股票
                filtered_data = market_data[market_data['code'] == stock_code]
                if not filtered_data.empty:
                    response = {
                        "type": "market_data",
                        "data": filtered_data.iloc[0].to_dict(),
                        "timestamp": datetime.now().isoformat()
                    }
                else:
                    response = {
                        "type": "error",
                        "message": f"未找到股票代码 {stock_code} 的数据",
                        "timestamp": datetime.now().isoformat()
                    }
            else:
                # 返回所有股票数据（限制数量）
                limit = data.get('limit', 50)
                response = {
                    "type": "market_data_batch",
                    "data": market_data.head(limit).to_dict('records'),
                    "count": len(market_data),
                    "timestamp": datetime.now().isoformat()
                }

            await self.connection_manager.send_to_user(user_id, response)

        except Exception as e:
            logger.error(f"处理市场数据请求失败: {e}")
            await self.connection_manager.send_to_user(user_id, {
                "type": "error",
                "message": f"获取市场数据失败: {str(e)}",
                "timestamp": datetime.now().isoformat()
            })

    async def handle_technical_analysis_request(self, user_id: str, data: Dict):
        """处理技术分析请求"""
        try:
            stock_code = data.get('stock_code')
            if not stock_code:
                raise ValueError("股票代码不能为空")

            # 获取技术分析数据
            technical_data = self.technical_analyzer.analyze_stock(stock_code)

            response = {
                "type": "technical_analysis",
                "stock_code": stock_code,
                "data": technical_data,
                "timestamp": datetime.now().isoformat()
            }

            await self.connection_manager.send_to_user(user_id, response)

        except Exception as e:
            logger.error(f"处理技术分析请求失败: {e}")
            await self.connection_manager.send_to_user(user_id, {
                "type": "error",
                "message": f"技术分析失败: {str(e)}",
                "timestamp": datetime.now().isoformat()
            })

    async def handle_valuation_analysis_request(self, user_id: str, data: Dict):
        """处理估值分析请求"""
        try:
            stock_code = data.get('stock_code')
            if not stock_code:
                raise ValueError("股票代码不能为空")

            # 获取估值分析数据
            valuation_data = self.valuation_analyzer.analyze_stock(stock_code)

            response = {
                "type": "valuation_analysis",
                "stock_code": stock_code,
                "data": valuation_data,
                "timestamp": datetime.now().isoformat()
            }

            await self.connection_manager.send_to_user(user_id, response)

        except Exception as e:
            logger.error(f"处理估值分析请求失败: {e}")
            await self.connection_manager.send_to_user(user_id, {
                "type": "error",
                "message": f"估值分析失败: {str(e)}",
                "timestamp": datetime.now().isoformat()
            })

    async def broadcast_market_update(self, update_data: Dict):
        """广播市场更新"""
        # 广播给订阅了市场数据的用户
        message = {
            "type": "market_update",
            "data": update_data,
            "timestamp": datetime.now().isoformat()
        }

        await self.connection_manager.broadcast(message)

    async def broadcast_alert(self, alert_data: Dict):
        """广播告警信息"""
        message = {
            "type": "alert",
            "data": alert_data,
            "timestamp": datetime.now().isoformat()
        }

        # 广播给所有用户
        await self.connection_manager.broadcast(message)


class AlertHandler:
    """告警处理器"""

    def __init__(self, connection_manager: ConnectionManager):
        self.connection_manager = connection_manager

    async def handle_price_alert(self, user_id: str, alert_data: Dict):
        """处理价格告警"""
        # 存储用户告警设置
        # TODO: 实现告警存储逻辑

        response = {
            "type": "price_alert_set",
            "message": "价格告警已设置",
            "alert_data": alert_data,
            "timestamp": datetime.now().isoformat()
        }

        await self.connection_manager.send_to_user(user_id, response)

    async def handle_alert_trigger(self, alert_type: str, alert_data: Dict):
        """处理告警触发"""
        # 广播告警信息给订阅了相关告警的用户
        message = {
            "type": "alert_triggered",
            "alert_type": alert_type,
            "data": alert_data,
            "timestamp": datetime.now().isoformat()
        }

        await self.connection_manager.broadcast(message)


class WebSocketServer:
    """WebSocket服务器主类"""

    def __init__(self):
        self.connection_manager = ConnectionManager()
        self.market_handler = MarketDataHandler(self.connection_manager)
        self.alert_handler = AlertHandler(self.connection_manager)
        self.message_queue = asyncio.Queue()
        self.running = False

    async def handle_client(self, websocket: WebSocket, user_id: str, user_data: Dict = None):
        """处理客户端连接"""
        await self.connection_manager.connect(websocket, user_id, user_data)

        try:
            while True:
                # 接收客户端消息
                data = await websocket.receive_text()
                message = json.loads(data)

                await self.process_message(user_id, message)

        except WebSocketDisconnect:
            self.connection_manager.disconnect(websocket, user_id)
        except Exception as e:
            logger.error(f"处理客户端消息失败: {e}")
            self.connection_manager.disconnect(websocket, user_id)

    async def process_message(self, user_id: str, message: Dict):
        """处理客户端消息"""
        message_type = message.get('type')

        logger.info(f"收到用户 {user_id} 的消息: {message_type}")

        try:
            if message_type == 'subscribe':
                # 订阅主题
                topic = message.get('topic')
                if topic:
                    await self.connection_manager.subscribe(user_id, topic)

            elif message_type == 'unsubscribe':
                # 取消订阅
                topic = message.get('topic')
                if topic:
                    await self.connection_manager.unsubscribe(user_id, topic)

            elif message_type == 'market_data':
                # 获取市场数据
                await self.market_handler.handle_market_data_request(user_id, message)

            elif message_type == 'technical_analysis':
                # 获取技术分析
                await self.market_handler.handle_technical_analysis_request(user_id, message)

            elif message_type == 'valuation_analysis':
                # 获取估值分析
                await self.market_handler.handle_valuation_analysis_request(user_id, message)

            elif message_type == 'set_price_alert':
                # 设置价格告警
                await self.alert_handler.handle_price_alert(user_id, message)

            elif message_type == 'ping':
                # 心跳检测
                await self.connection_manager.send_personal_message({
                    "type": "pong",
                    "timestamp": datetime.now().isoformat()
                }, None)  # 需要传入websocket对象

            else:
                await self.connection_manager.send_to_user(user_id, {
                    "type": "error",
                    "message": f"未知的消息类型: {message_type}",
                    "timestamp": datetime.now().isoformat()
                })

        except Exception as e:
            logger.error(f"处理消息失败: {e}")
            await self.connection_manager.send_to_user(user_id, {
                "type": "error",
                "message": f"处理请求失败: {str(e)}",
                "timestamp": datetime.now().isoformat()
            })

    async def start_background_tasks(self):
        """启动后台任务"""
        self.running = True

        # 数据同步任务
        asyncio.create_task(self.sync_data_periodically())

        # 心跳检测任务
        asyncio.create_task(self.check_connections_periodically())

        logger.info("WebSocket后台任务已启动")

    async def stop_background_tasks(self):
        """停止后台任务"""
        self.running = False
        logger.info("WebSocket后台任务已停止")

    async def sync_data_periodically(self):
        """定期同步数据"""
        while self.running:
            try:
                # 获取最新市场数据
                sync_service = SyncService()
                market_data = await sync_service.get_latest_market_data()

                # 广播数据更新
                if not market_data.empty:
                    await self.market_handler.broadcast_market_update({
                        "market_data": market_data.head(10).to_dict('records'),
                        "updated_at": datetime.now().isoformat()
                    })

                # 每30秒同步一次
                await asyncio.sleep(30)

            except Exception as e:
                logger.error(f"定期数据同步失败: {e}")
                await asyncio.sleep(60)  # 出错时等待更长时间

    async def check_connections_periodically(self):
        """定期检查连接"""
        while self.running:
            try:
                # 发送心跳检测给所有连接
                await self.connection_manager.broadcast({
                    "type": "ping",
                    "timestamp": datetime.now().isoformat()
                })

                # 每60秒检查一次
                await asyncio.sleep(60)

            except Exception as e:
                logger.error(f"连接检查失败: {e}")

    async def get_stats(self) -> Dict:
        """获取服务器统计信息"""
        return {
            "connection_stats": await self.connection_manager.get_connection_stats(),
            "server_status": "running" if self.running else "stopped",
            "timestamp": datetime.now().isoformat()
        }


# 全局WebSocket服务器实例
ws_server = WebSocketServer()


async def websocket_endpoint(websocket: WebSocket, user_id: str = "anonymous", user_data: str = "{}"):
    """WebSocket端点函数"""
    import json
    data = json.loads(user_data)
    await ws_server.handle_client(websocket, user_id, data)