"""
WebSocket消息处理器
处理各种类型的消息请求
"""

import asyncio
import json
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from pydantic import BaseModel

from core.config import config
from core.database import get_db
from collectors.market import MarketCollector
from collectors.sector import SectorCollector
from collectors.northbound import NorthboundCollector
from collectors.financials import FinancialsCollector
from services.sync import SyncService
from analyzers.technical import TechnicalAnalyzer
from analyzers.valuation import ValuationAnalyzer
from analyzers.sentiment import SentimentAnalyzer

logger = logging.getLogger(__name__)


class BaseMessageHandler:
    """基础消息处理器"""

    def __init__(self, connection_manager):
        self.connection_manager = connection_manager

    async def handle(self, user_id: str, message: Dict):
        """处理消息（子类实现）"""
        raise NotImplementedError


class MarketDataHandler(BaseMessageHandler):
    """市场数据处理器"""

    def __init__(self, connection_manager):
        super().__init__(connection_manager)
        self.market_collector = MarketCollector()
        self.sync_service = SyncService()

    async def handle(self, user_id: str, message: Dict):
        """处理市场数据请求"""
        try:
            data_type = message.get('data_type', 'latest')
            stock_code = message.get('stock_code')
            limit = message.get('limit', 50)

            if data_type == 'latest':
                # 获取最新行情数据
                market_data = await self.sync_service.get_latest_market_data()

                if stock_code:
                    # 过滤特定股票
                    filtered_data = market_data[market_data['code'] == stock_code]
                    if not filtered_data.empty:
                        response = {
                            "type": "market_data_single",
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
                    # 返回股票列表
                    response = {
                        "type": "market_data_batch",
                        "data": market_data.head(limit).to_dict('records'),
                        "count": len(market_data),
                        "timestamp": datetime.now().isoformat()
                    }

            elif data_type == 'historical':
                # 获取历史数据
                days = message.get('days', 7)
                historical_data = self.market_collector.get_historical_data(days)
                response = {
                    "type": "market_data_historical",
                    "data": historical_data.to_dict('records') if historical_data else [],
                    "days": days,
                    "timestamp": datetime.now().isoformat()
                }

            elif data_type == 'realtime':
                # 实时数据推送（模拟）
                response = {
                    "type": "market_data_realtime",
                    "message": "实时数据推送已启用",
                    "subscription": "market_realtime",
                    "timestamp": datetime.now().isoformat()
                }
                # 自动订阅实时数据
                await self.connection_manager.subscribe(user_id, "market_realtime")

            else:
                response = {
                    "type": "error",
                    "message": f"不支持的数据类型: {data_type}",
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


class SectorDataHandler(BaseMessageHandler):
    """板块数据处理器"""

    def __init__(self, connection_manager):
        super().__init__(connection_manager)
        self.sector_collector = SectorCollector()
        self.sync_service = SyncService()

    async def handle(self, user_id: str, message: Dict):
        """处理板块数据请求"""
        try:
            data_type = message.get('data_type', 'fund_flow')

            if data_type == 'fund_flow':
                # 板块资金流向
                sector_data = await self.sync_service.get_sector_fund_flow()
                response = {
                    "type": "sector_fund_flow",
                    "data": sector_data.to_dict('records') if sector_data else [],
                    "timestamp": datetime.now().isoformat()
                }

            elif data_type == 'ranking':
                # 板块排名
                ranking_type = message.get('ranking_type', 'change_pct')
                sector_ranking = self.sector_collector.get_sector_ranking(ranking_type)
                response = {
                    "type": "sector_ranking",
                    "data": sector_ranking.to_dict('records') if sector_ranking else [],
                    "ranking_type": ranking_type,
                    "timestamp": datetime.now().isoformat()
                }

            elif data_type == 'realtime':
                # 实时板块数据
                response = {
                    "type": "sector_data_realtime",
                    "message": "板块实时数据推送已启用",
                    "subscription": "sector_realtime",
                    "timestamp": datetime.now().isoformat()
                }
                await self.connection_manager.subscribe(user_id, "sector_realtime")

            else:
                response = {
                    "type": "error",
                    "message": f"不支持的板块数据类型: {data_type}",
                    "timestamp": datetime.now().isoformat()
                }

            await self.connection_manager.send_to_user(user_id, response)

        except Exception as e:
            logger.error(f"处理板块数据请求失败: {e}")
            await self.connection_manager.send_to_user(user_id, {
                "type": "error",
                "message": f"获取板块数据失败: {str(e)}",
                "timestamp": datetime.now().isoformat()
            })


class AnalysisHandler(BaseMessageHandler):
    """分析数据处理器"""

    def __init__(self, connection_manager):
        super().__init__(connection_manager)
        self.technical_analyzer = TechnicalAnalyzer()
        self.valuation_analyzer = ValuationAnalyzer()
        self.sentiment_analyzer = SentimentAnalyzer()

    async def handle(self, user_id: str, message: Dict):
        """处理分析数据请求"""
        try:
            analysis_type = message.get('analysis_type')
            stock_code = message.get('stock_code')

            if not analysis_type or not stock_code:
                raise ValueError("分析类型和股票代码不能为空")

            if analysis_type == 'technical':
                # 技术分析
                technical_data = self.technical_analyzer.analyze_stock(stock_code)
                response = {
                    "type": "analysis_technical",
                    "stock_code": stock_code,
                    "data": technical_data,
                    "timestamp": datetime.now().isoformat()
                }

            elif analysis_type == 'valuation':
                # 估值分析
                valuation_data = self.valuation_analyzer.analyze_stock(stock_code)
                response = {
                    "type": "analysis_valuation",
                    "stock_code": stock_code,
                    "data": valuation_data,
                    "timestamp": datetime.now().isoformat()
                }

            elif analysis_type == 'sentiment':
                # 情绪分析
                sentiment_data = self.sentiment_analyzer.analyze_stock(stock_code)
                response = {
                    "type": "analysis_sentiment",
                    "stock_code": stock_code,
                    "data": sentiment_data,
                    "timestamp": datetime.now().isoformat()
                }

            elif analysis_type == 'comprehensive':
                # 综合分析
                technical_data = self.technical_analyzer.analyze_stock(stock_code)
                valuation_data = self.valuation_analyzer.analyze_stock(stock_code)
                sentiment_data = self.sentiment_analyzer.analyze_stock(stock_code)

                response = {
                    "type": "analysis_comprehensive",
                    "stock_code": stock_code,
                    "data": {
                        "technical": technical_data,
                        "valuation": valuation_data,
                        "sentiment": sentiment_data,
                        "summary": self._generate_summary(technical_data, valuation_data, sentiment_data)
                    },
                    "timestamp": datetime.now().isoformat()
                }

            else:
                response = {
                    "type": "error",
                    "message": f"不支持的分析类型: {analysis_type}",
                    "timestamp": datetime.now().isoformat()
                }

            await self.connection_manager.send_to_user(user_id, response)

        except Exception as e:
            logger.error(f"处理分析数据请求失败: {e}")
            await self.connection_manager.send_to_user(user_id, {
                "type": "error",
                "message": f"分析失败: {str(e)}",
                "timestamp": datetime.now().isoformat()
            })

    def _generate_summary(self, technical_data: Dict, valuation_data: Dict, sentiment_data: Dict) -> Dict:
        """生成综合分析摘要"""
        # TODO: 实现综合分析逻辑
        return {
            "overall_rating": "中性",
            "recommendation": "持有",
            "risk_level": "中等",
            "key_points": [
                "技术指标显示股价处于震荡区间",
                "估值水平相对合理",
                "市场情绪偏向谨慎"
            ]
        }


class AlertHandler(BaseMessageHandler):
    """告警处理器"""

    def __init__(self, connection_manager):
        super().__init__(connection_manager)
        self.user_alerts = {}  # user_id -> list of alerts

    async def handle(self, user_id: str, message: Dict):
        """处理告警相关请求"""
        try:
            action = message.get('action')

            if action == 'set':
                # 设置告警
                alert_data = message.get('alert_data')
                await self._set_alert(user_id, alert_data)

            elif action == 'get':
                # 获取用户告警
                alerts = self._get_user_alerts(user_id)
                response = {
                    "type": "alert_list",
                    "alerts": alerts,
                    "timestamp": datetime.now().isoformat()
                }
                await self.connection_manager.send_to_user(user_id, response)

            elif action == 'remove':
                # 移除告警
                alert_id = message.get('alert_id')
                await self._remove_alert(user_id, alert_id)

            elif action == 'subscribe':
                # 订阅告警推送
                alert_type = message.get('alert_type', 'all')
                await self.connection_manager.subscribe(user_id, f"alert_{alert_type}")

                response = {
                    "type": "alert_subscribed",
                    "message": f"已订阅{alert_type}告警",
                    "alert_type": alert_type,
                    "timestamp": datetime.now().isoformat()
                }
                await self.connection_manager.send_to_user(user_id, response)

            else:
                response = {
                    "type": "error",
                    "message": f"不支持的告警操作: {action}",
                    "timestamp": datetime.now().isoformat()
                }
                await self.connection_manager.send_to_user(user_id, response)

        except Exception as e:
            logger.error(f"处理告警请求失败: {e}")
            await self.connection_manager.send_to_user(user_id, {
                "type": "error",
                "message": f"告警处理失败: {str(e)}",
                "timestamp": datetime.now().isoformat()
            })

    async def _set_alert(self, user_id: str, alert_data: Dict):
        """设置告警"""
        if user_id not in self.user_alerts:
            self.user_alerts[user_id] = []

        alert = {
            "id": f"alert_{len(self.user_alerts[user_id]) + 1}",
            "type": alert_data.get('type'),
            "stock_code": alert_data.get('stock_code'),
            "condition": alert_data.get('condition'),
            "threshold": alert_data.get('threshold'),
            "enabled": True,
            "created_at": datetime.now().isoformat()
        }

        self.user_alerts[user_id].append(alert)

        response = {
            "type": "alert_set",
            "message": "告警设置成功",
            "alert": alert,
            "timestamp": datetime.now().isoformat()
        }
        await self.connection_manager.send_to_user(user_id, response)

    def _get_user_alerts(self, user_id: str) -> List[Dict]:
        """获取用户告警列表"""
        return self.user_alerts.get(user_id, [])

    async def _remove_alert(self, user_id: str, alert_id: str):
        """移除告警"""
        if user_id in self.user_alerts:
            self.user_alerts[user_id] = [alert for alert in self.user_alerts[user_id] if alert['id'] != alert_id]

        response = {
            "type": "alert_removed",
            "message": f"告警 {alert_id} 已移除",
            "timestamp": datetime.now().isoformat()
        }
        await self.connection_manager.send_to_user(user_id, response)


class MessageHandlerFactory:
    """消息处理器工厂"""

    @staticmethod
    def create_handler(message_type: str, connection_manager) -> BaseMessageHandler:
        """创建消息处理器"""
        handlers = {
            'market_data': MarketDataHandler,
            'sector_data': SectorDataHandler,
            'analysis': AnalysisHandler,
            'alert': AlertHandler
        }

        handler_class = handlers.get(message_type)
        if not handler_class:
            raise ValueError(f"不支持的消息类型: {message_type}")

        return handler_class(connection_manager)


class WebSocketMessageRouter:
    """WebSocket消息路由器"""

    def __init__(self, connection_manager):
        self.connection_manager = connection_manager
        self.handlers = {}

        # 注册所有处理器
        self._register_handlers()

    def _register_handlers(self):
        """注册消息处理器"""
        # 这里可以动态注册处理器
        pass

    async def route_message(self, user_id: str, message: Dict):
        """路由消息到相应的处理器"""
        try:
            message_type = message.get('message_type', 'market_data')
            handler = MessageHandlerFactory.create_handler(message_type, self.connection_manager)
            await handler.handle(user_id, message)

        except ValueError as e:
            logger.error(f"路由消息失败: {e}")
            await self.connection_manager.send_to_user(user_id, {
                "type": "error",
                "message": str(e),
                "timestamp": datetime.now().isoformat()
            })

        except Exception as e:
            logger.error(f"处理消息时发生错误: {e}")
            await self.connection_manager.send_to_user(user_id, {
                "type": "error",
                "message": "处理请求时发生错误",
                "timestamp": datetime.now().isoformat()
            })


# 全局消息路由器实例
message_router = WebSocketMessageRouter(connection_manager)