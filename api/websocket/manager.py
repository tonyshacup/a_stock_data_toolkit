"""
WebSocket连接管理器
管理WebSocket连接、订阅、消息广播等功能
"""

import asyncio
import json
import logging
from typing import Dict, List, Set, Optional, Any
from datetime import datetime
from fastapi import WebSocket, WebSocketDisconnect
from pydantic import BaseModel

logger = logging.getLogger(__name__)


class Connection:
    """WebSocket连接对象"""

    def __init__(self, websocket: WebSocket, user_id: str, user_data: Dict = None):
        self.websocket = websocket
        self.user_id = user_id
        self.user_data = user_data or {}
        self.connected_at = datetime.now()
        self.last_active = datetime.now()
        self.subscriptions = set()

    async def send_message(self, message: Dict):
        """发送消息"""
        try:
            await self.websocket.send_text(json.dumps(message, ensure_ascii=False))
            self.last_active = datetime.now()
        except Exception as e:
            logger.error(f"发送消息失败: {e}")
            raise


class Subscription:
    """订阅对象"""

    def __init__(self, topic: str, user_id: str):
        self.topic = topic
        self.user_id = user_id
        self.created_at = datetime.now()
        self.last_active = datetime.now()

    def update_activity(self):
        """更新活动时间"""
        self.last_active = datetime.now()


class TopicManager:
    """主题管理器"""

    def __init__(self):
        self.topic_subscriptions: Dict[str, Set[str]] = {}  # topic -> user_ids
        self.user_subscriptions: Dict[str, Set[str]] = {}   # user_id -> topics

    def subscribe(self, user_id: str, topic: str):
        """订阅主题"""
        if topic not in self.topic_subscriptions:
            self.topic_subscriptions[topic] = set()

        if user_id not in self.user_subscriptions:
            self.user_subscriptions[user_id] = set()

        self.topic_subscriptions[topic].add(user_id)
        self.user_subscriptions[user_id].add(topic)

        logger.debug(f"用户 {user_id} 订阅主题: {topic}")

    def unsubscribe(self, user_id: str, topic: str):
        """取消订阅主题"""
        if topic in self.topic_subscriptions and user_id in self.topic_subscriptions[topic]:
            self.topic_subscriptions[topic].discard(user_id)
            if not self.topic_subscriptions[topic]:
                del self.topic_subscriptions[topic]

        if user_id in self.user_subscriptions and topic in self.user_subscriptions[user_id]:
            self.user_subscriptions[user_id].discard(topic)
            if not self.user_subscriptions[user_id]:
                del self.user_subscriptions[user_id]

        logger.debug(f"用户 {user_id} 取消订阅主题: {topic}")

    def get_subscribers(self, topic: str) -> Set[str]:
        """获取主题订阅者"""
        return self.topic_subscriptions.get(topic, set()).copy()

    def get_user_topics(self, user_id: str) -> Set[str]:
        """获取用户订阅的主题"""
        return self.user_subscriptions.get(user_id, set()).copy()

    def get_topic_stats(self) -> Dict[str, int]:
        """获取主题订阅统计"""
        return {topic: len(users) for topic, users in self.topic_subscriptions.items()}

    def cleanup_inactive_subscriptions(self, max_inactive_hours: int = 24):
        """清理不活跃的订阅"""
        cutoff_time = datetime.now().timestamp() - (max_inactive_hours * 3600)

        # TODO: 实现不活跃订阅清理逻辑
        pass


class EnhancedConnectionManager:
    """增强的WebSocket连接管理器"""

    def __init__(self):
        # 活跃连接
        self.connections: Dict[str, Connection] = {}
        # 主题管理器
        self.topic_manager = TopicManager()
        # 消息队列
        self.message_queue = asyncio.Queue()
        # 统计信息
        self.stats = {
            "total_connections": 0,
            "active_connections": 0,
            "total_messages_sent": 0,
            "total_messages_received": 0,
            "topics_count": 0
        }

    async def connect(self, websocket: WebSocket, user_id: str, user_data: Dict = None):
        """建立连接"""
        await websocket.accept()

        # 创建连接对象
        connection = Connection(websocket, user_id, user_data)
        self.connections[user_id] = connection

        # 更新统计
        self.stats["total_connections"] += 1
        self.stats["active_connections"] += 1

        logger.info(f"用户 {user_id} 连接成功，总连接数: {self.stats['active_connections']}")

        # 发送欢迎消息
        await connection.send_message({
            "type": "connection_established",
            "message": "连接已建立",
            "timestamp": datetime.now().isoformat(),
            "user_id": user_id,
            "server_info": {
                "version": "1.0.0",
                "max_connections": 1000
            }
        })

        # 发送订阅状态
        await self.send_subscription_status(user_id)

    def disconnect(self, user_id: str):
        """断开连接"""
        if user_id in self.connections:
            del self.connections[user_id]
            self.stats["active_connections"] -= 1

            logger.info(f"用户 {user_id} 断开连接，剩余连接数: {self.stats['active_connections']}")

    async def send_personal_message(self, user_id: str, message: Dict):
        """向用户发送个人消息"""
        self.stats["total_messages_sent"] += 1

        if user_id in self.connections:
            try:
                await self.connections[user_id].send_message(message)
            except Exception as e:
                logger.error(f"发送个人消息失败: {e}")
                # 发送失败，断开连接
                self.disconnect(user_id)
        else:
            logger.warning(f"用户 {user_id} 不存在或已断开连接")

    async def send_to_user(self, user_id: str, message: Dict):
        """向用户发送消息（别名）"""
        await self.send_personal_message(user_id, message)

    async def broadcast_to_topic(self, topic: str, message: Dict, exclude_user: str = None):
        """向主题订阅者广播消息"""
        self.stats["total_messages_sent"] += 1

        subscribers = self.topic_manager.get_subscribers(topic)
        if not subscribers:
            logger.debug(f"主题 {topic} 没有订阅者")
            return

        # 向每个订阅者发送消息
        for user_id in subscribers:
            if exclude_user and user_id == exclude_user:
                continue

            if user_id in self.connections:
                try:
                    await self.connections[user_id].send_message(message)
                except Exception as e:
                    logger.error(f"向用户 {user_id} 发送主题消息失败: {e}")
                    self.disconnect(user_id)

    async def broadcast(self, message: Dict, exclude_user: str = None):
        """广播消息给所有用户"""
        self.stats["total_messages_sent"] += 1

        for user_id, connection in self.connections.items():
            if exclude_user and user_id == exclude_user:
                continue

            try:
                await connection.send_message(message)
            except Exception as e:
                logger.error(f"广播消息到用户 {user_id} 失败: {e}")
                self.disconnect(user_id)

    async def subscribe(self, user_id: str, topic: str):
        """用户订阅主题"""
        self.topic_manager.subscribe(user_id, topic)

        # 订阅确认
        await self.send_personal_message(user_id, {
            "type": "subscription_confirmed",
            "topic": topic,
            "timestamp": datetime.now().isoformat()
        })

    async def unsubscribe(self, user_id: str, topic: str):
        """用户取消订阅主题"""
        self.topic_manager.unsubscribe(user_id, topic)

        # 取消订阅确认
        await self.send_personal_message(user_id, {
            "type": "unsubscription_confirmed",
            "topic": topic,
            "timestamp": datetime.now().isoformat()
        })

    async def send_subscription_status(self, user_id: str):
        """发送用户订阅状态"""
        topics = self.topic_manager.get_user_topics(user_id)

        await self.send_personal_message(user_id, {
            "type": "subscription_status",
            "subscriptions": list(topics),
            "timestamp": datetime.now().isoformat()
        })

    async def handle_message(self, user_id: str, message: Dict):
        """处理客户端消息"""
        self.stats["total_messages_received"] += 1

        # 更新连接活动时间
        if user_id in self.connections:
            self.connections[user_id].last_active = datetime.now()

        message_type = message.get('type')

        logger.debug(f"收到用户 {user_id} 的消息: {message_type}")

        if message_type == 'subscribe':
            # 订阅主题
            topic = message.get('topic')
            if topic:
                await self.subscribe(user_id, topic)

        elif message_type == 'unsubscribe':
            # 取消订阅
            topic = message.get('topic')
            if topic:
                await self.unsubscribe(user_id, topic)

        elif message_type == 'get_subscription_status':
            # 获取订阅状态
            await self.send_subscription_status(user_id)

        elif message_type == 'ping':
            # 心跳响应
            await self.send_personal_message(user_id, {
                "type": "pong",
                "timestamp": datetime.now().isoformat()
            })

        elif message_type == 'get_stats':
            # 获取服务器统计
            await self.send_personal_message(user_id, {
                "type": "stats",
                "data": self.get_stats(),
                "timestamp": datetime.now().isoformat()
            })

        else:
            # 未知消息类型
            await self.send_personal_message(user_id, {
                "type": "error",
                "message": f"未知的消息类型: {message_type}",
                "timestamp": datetime.now().isoformat()
            })

    def get_stats(self) -> Dict:
        """获取服务器统计信息"""
        return {
            **self.stats,
            "topics": self.topic_manager.get_topic_stats(),
            "connected_users": list(self.connections.keys()),
            "server_time": datetime.now().isoformat()
        }

    def get_user_info(self, user_id: str) -> Optional[Dict]:
        """获取用户信息"""
        if user_id in self.connections:
            connection = self.connections[user_id]
            return {
                "user_id": user_id,
                "connected_at": connection.connected_at.isoformat(),
                "last_active": connection.last_active.isoformat(),
                "subscriptions": list(connection.subscriptions),
                "user_data": connection.user_data
            }
        return None

    async def cleanup_inactive_connections(self, max_inactive_seconds: int = 300):
        """清理不活跃的连接"""
        cutoff_time = datetime.now().timestamp() - max_inactive_seconds
        inactive_users = []

        for user_id, connection in self.connections.items():
            if connection.last_active.timestamp() < cutoff_time:
                inactive_users.append(user_id)

        # 断开不活跃的连接
        for user_id in inactive_users:
            logger.info(f"清理不活跃连接: {user_id}")
            self.disconnect(user_id)

        if inactive_users:
            logger.info(f"清理了 {len(inactive_users)} 个不活跃连接")

    async def start_background_tasks(self):
        """启动后台任务"""
        # 定期清理不活跃连接
        asyncio.create_task(self._cleanup_task())

        logger.info("WebSocket后台任务已启动")

    async def stop_background_tasks(self):
        """停止后台任务"""
        logger.info("WebSocket后台任务已停止")

    async def _cleanup_task(self):
        """清理任务"""
        while True:
            try:
                # 每5分钟清理一次不活跃连接
                await self.cleanup_inactive_connections()
                await asyncio.sleep(300)
            except Exception as e:
                logger.error(f"清理任务失败: {e}")
                await asyncio.sleep(60)


# 全局连接管理器实例
connection_manager = EnhancedConnectionManager()