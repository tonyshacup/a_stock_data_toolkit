"""
告警服务模块 - IMPLEMENTATION_PLAN.md
实现数据监控和告警通知功能
"""

import smtplib
import requests
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Callable
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from pathlib import Path
import threading
import time

from core.config import config
from core.rate_limiter import RateLimiter
from collectors.market import MarketCollector
from collectors.enhanced.fund_flow import FundFlowCollector

logger = logging.getLogger(__name__)

class AlertService:
    """告警服务"""

    def __init__(self):
        self.rate_limiter = RateLimiter()
        self.is_running = False
        self.alert_thread = None
        self.alert_history = []
        self.active_alerts = []
        self.alert_rules = {}
        self.notification_channels = {}

        # 定义默认告警规则
        self.default_rules = {
            'price_alert': {
                'enabled': True,
                'description': '价格异常告警',
                'condition': lambda data: abs(data.get('change_pct', 0)) > 5,
                'severity': 'high',
                'cooldown_minutes': 60
            },
            'volume_alert': {
                'enabled': True,
                'description': '成交量异常告警',
                'condition': lambda data: data.get('volume_ratio', 0) > 2,
                'severity': 'medium',
                'cooldown_minutes': 30
            },
            'northbound_alert': {
                'enabled': True,
                'description': '北向资金异常告警',
                'condition': lambda data: abs(data.get('net_inflow', 0)) > 50,
                'severity': 'high',
                'cooldown_minutes': 120
            },
            'sector_alert': {
                'enabled': True,
                'description': '板块资金异常告警',
                'condition': lambda data: abs(data.get('net_inflow', 0)) > 100,
                'severity': 'medium',
                'cooldown_minutes': 60
            }
        }

        # 定义通知渠道
        self.default_channels = {
            'email': {
                'enabled': True,
                'type': 'email',
                'config': {
                    'smtp_server': config.get('email.smtp_server'),
                    'smtp_port': config.get('email.smtp_port', 587),
                    'username': config.get('email.username'),
                    'password': config.get('email.password'),
                    'from_address': config.get('email.from_address')
                }
            },
            'webhook': {
                'enabled': True,
                'type': 'webhook',
                'config': {
                    'url': config.get('webhook.url'),
                    'method': 'POST',
                    'headers': {
                        'Content-Type': 'application/json'
                    }
                }
            },
            'log': {
                'enabled': True,
                'type': 'log'
            }
        }

    def setup_alert_rules(self, rules: Dict[str, Any]):
        """设置告警规则"""
        self.alert_rules.update(rules)
        logger.info(f"告警规则已设置: {len(rules)} 条")

    def setup_notification_channels(self, channels: Dict[str, Any]):
        """设置通知渠道"""
        self.notification_channels.update(channels)
        logger.info(f"通知渠道已设置: {len(channels)} 个")

    def start_alert_service(self):
        """启动告警服务"""
        if self.is_running:
            logger.warning("告警服务已在运行")
            return

        logger.info("启动告警服务...")

        # 合并默认配置
        for rule_name, rule in self.default_rules.items():
            if rule_name not in self.alert_rules:
                self.alert_rules[rule_name] = rule

        for channel_name, channel in self.default_channels.items():
            if channel_name not in self.notification_channels:
                self.notification_channels[channel_name] = channel

        self.is_running = True

        # 启动告警线程
        self.alert_thread = threading.Thread(target=self._run_alert_monitor, daemon=True)
        self.alert_thread.start()

        logger.info("告警服务启动成功")

    def stop_alert_service(self):
        """停止告警服务"""
        if not self.is_running:
            logger.warning("告警服务未运行")
            return

        logger.info("停止告警服务...")
        self.is_running = False

        # 等待线程结束
        if self.alert_thread:
            self.alert_thread.join(timeout=5)

        logger.info("告警服务已停止")

    def _run_alert_monitor(self):
        """运行告警监控主循环"""
        while self.is_running:
            try:
                # 监控各种数据
                self._monitor_market_data()
                self._monitor_northbound_data()
                self._monitor_sector_data()
                self._monitor_enhanced_data()

                # 清理过期告警
                self._cleanup_expired_alerts()

                # 休眠一段时间
                time.sleep(60)  # 每分钟检查一次

            except Exception as e:
                logger.error(f"告警监控异常: {e}")
                time.sleep(60)

    def _monitor_market_data(self):
        """监控市场数据"""
        try:
            # 获取最新行情数据
            market_collector = MarketCollector()
            market_data = market_collector.collect_latest()

            if market_data is None or market_data.empty:
                return

            # 检查每只股票
            for _, stock in market_data.iterrows():
                self._check_stock_alerts(stock)

        except Exception as e:
            logger.error(f"市场数据监控失败: {e}")

    def _monitor_northbound_data(self):
        """监控北向资金数据"""
        try:
            # 获取北向资金数据
            from collectors.northbound import NorthboundCollector
            northbound_collector = NorthboundCollector()
            northbound_data = northbound_collector.collect_latest()

            if northbound_data is None or northbound_data.empty:
                return

            # 检查北向资金规则
            self._check_northbound_alerts(northbound_data.iloc[0])

        except Exception as e:
            logger.error(f"北向资金监控失败: {e}")

    def _monitor_sector_data(self):
        """监控板块数据"""
        try:
            # 获取板块资金数据
            from collectors.sector import SectorCollector
            sector_collector = SectorCollector()
            sector_data = sector_collector.collect()

            if sector_data is None or sector_data.empty:
                return

            # 检查板块资金规则
            self._check_sector_alerts(sector_data)

        except Exception as e:
            logger.error(f"板块数据监控失败: {e}")

    def _monitor_enhanced_data(self):
        """监控增强数据"""
        try:
            # 监控龙虎榜
            self._monitor_dragon_tiger()
            # 监控涨停板
            self._monitor_zhangting()
            # 监控资金流
            self._monitor_fund_flow()

        except Exception as e:
            logger.error(f"增强数据监控失败: {e}")

    def _check_stock_alerts(self, stock_data: Dict):
        """检查股票告警"""
        stock_code = stock_data.get('code', 'N/A')

        # 检查价格告警
        if self._should_trigger_alert('price_alert', stock_code):
            if self.default_rules['price_alert']['condition'](stock_data):
                alert = {
                    'type': 'price_alert',
                    'code': stock_code,
                    'name': stock_data.get('name', ''),
                    'message': f"股票 {stock_code} {stock_data.get('name', '')} 价格异常波动: {stock_data.get('change_pct', 0):.2f}%",
                    'severity': self.default_rules['price_alert']['severity'],
                    'timestamp': datetime.now().isoformat(),
                    'data': stock_data
                }
                self.trigger_alert(alert)

        # 检查成交量告警
        if self._should_trigger_alert('volume_alert', stock_code):
            if self.default_rules['volume_alert']['condition'](stock_data):
                alert = {
                    'type': 'volume_alert',
                    'code': stock_code,
                    'name': stock_data.get('name', ''),
                    'message': f"股票 {stock_code} {stock_data.get('name', '')} 成交量异常放大: {stock_data.get('volume_ratio', 0):.2f}倍",
                    'severity': self.default_rules['volume_alert']['severity'],
                    'timestamp': datetime.now().isoformat(),
                    'data': stock_data
                }
                self.trigger_alert(alert)

    def _check_northbound_alerts(self, northbound_data: Dict):
        """检查北向资金告警"""
        # 检查北向资金规则
        if self._should_trigger_alert('northbound_alert', 'NORTHBOUND'):
            if self.default_rules['northbound_alert']['condition'](northbound_data):
                alert = {
                    'type': 'northbound_alert',
                    'message': f"北向资金异常流入: {northbound_data.get('net_inflow', 0):.2f}亿元",
                    'severity': self.default_rules['northbound_alert']['severity'],
                    'timestamp': datetime.now().isoformat(),
                    'data': northbound_data
                }
                self.trigger_alert(alert)

    def _check_sector_alerts(self, sector_data: pd.DataFrame):
        """检查板块资金告警"""
        # 检查每个板块
        for _, sector in sector_data.iterrows():
            if self._should_trigger_alert('sector_alert', sector.get('sector', '')):
                if self.default_rules['sector_alert']['condition'](sector):
                    alert = {
                        'type': 'sector_alert',
                        'sector': sector.get('sector', ''),
                        'message': f"板块 {sector.get('sector', '')} 资金异常流入: {sector.get('net_inflow', 0):.2f}亿元",
                        'severity': self.default_rules['sector_alert']['severity'],
                        'timestamp': datetime.now().isoformat(),
                        'data: sector.to_dict()
                    }
                    self.trigger_alert(alert)

    def _monitor_dragon_tiger(self):
        """监控龙虎榜数据"""
        try:
            from collectors.enhanced.dragon_tiger import DragonTigerCollector
            collector = DragonTigerCollector()
            data = collector.collect()

            if data is not None and not data.empty:
                # 检查大额交易
                large_transactions = data[data['buy_amount'] > 100000000]  # 1亿以上
                for _, transaction in large_transactions.iterrows():
                    alert = {
                        'type': 'dragon_tiger_large_trade',
                        'code': transaction.get('stock_name', ''),
                        'broker': transaction.get('entrust_name', ''),
                        'amount': transaction.get('buy_amount', 0),
                        'message': f"龙虎榜大额交易: {transaction.get('stock_name', '')} {transaction.get('entrust_name', '')} 买入{transaction.get('buy_amount', 0):.0f}元",
                        'severity': 'medium',
                        'timestamp': datetime.now().isoformat()
                    }
                    self.trigger_alert(alert)

        except Exception as e:
            logger.error(f"龙虎榜监控失败: {e}")

    def _monitor_zhangting(self):
        """监控涨停板数据"""
        try:
            from collectors.enhanced.zhangting import ZhangtingPoolCollector
            collector = ZhangtingPoolCollector()
            data = collector.collect()

            if data is not None and not data.empty:
                # 检查涨停板数量
                limit_count = len(data)
                if limit_count > 100:
                    alert = {
                        'type': 'limit_up_count',
                        'count': limit_count,
                        'message': f"涨停板数量异常多: {limit_count}只",
                        'severity': 'medium',
                        'timestamp': datetime.now().isoformat()
                    }
                    self.trigger_alert(alert)

                # 检查连续涨停
                continuous_limits = data[data['limit_count'] > 2]
                if not continuous_limits.empty:
                    for _, limit in continuous_limits.iterrows():
                        alert = {
                            'type': 'continuous_limit',
                            'code': limit.get('name', ''),
                            'count': limit.get('limit_count', 0),
                            'message': f"连续涨停: {limit.get('name', '')} 连续涨停{limit.get('limit_count', 0)}天",
                            'severity': 'high',
                            'timestamp': datetime.now().isoformat()
                        }
                        self.trigger_alert(alert)

        except Exception as e:
            logger.error(f"涨停板监控失败: {e}")

    def _monitor_fund_flow(self):
        """监控资金流数据"""
        try:
            from collectors.enhanced.fund_flow import FundFlowCollector
            collector = FundFlowCollector()
            data = collector.get_main_force_stocks(10)

            if data is not None and not data.empty:
                # 检查大额主力流入
                large_inflows = data[data['main_net_buy'] > 5]  # 5亿以上
                for _, stock in large_inflows.iterrows():
                    alert = {
                        'type': 'main_force_large_inflow',
                        'code': stock.get('stock_name', ''),
                        'amount': stock.get('main_net_buy', 0),
                        'message': f"主力大额流入: {stock.get('stock_name', '')} 净买入{stock.get('main_net_buy', 0):.2f}亿元",
                        'severity': 'high',
                        'timestamp': datetime.now().isoformat()
                    }
                    self.trigger_alert(alert)

        except Exception as e:
            logger.error(f"资金流监控失败: {e}")

    def _should_trigger_alert(self, alert_type: str, identifier: str) -> bool:
        """检查是否应该触发告警（冷却时间控制）"""
        # 检查冷却时间
        cooldown_minutes = self.default_rules.get(alert_type, {}).get('cooldown_minutes', 60)
        cutoff_time = datetime.now() - timedelta(minutes=cooldown_minutes)

        # 检查最近的告警
        for alert in reversed(self.alert_history[-10:]):  # 检查最近10条告警
            if (alert['type'] == alert_type and
                alert.get('identifier') == identifier and
                datetime.fromisoformat(alert['timestamp']) > cutoff_time):
                return False

        return True

    def trigger_alert(self, alert: Dict[str, Any]):
        """触发告警"""
        try:
            # 添加标识符
            alert['identifier'] = f"{alert['type']}_{alert.get('code', alert.get('sector', 'N/A'))}"

            # 添加到活动告警和历史记录
            self.active_alerts.append(alert)
            self.alert_history.append(alert)

            # 限制历史记录长度
            if len(self.alert_history) > 1000:
                self.alert_history = self.alert_history[-1000:]

            logger.warning(f"告警触发: {alert['message']}")

            # 发送通知
            self._send_notifications(alert)

        except Exception as e:
            logger.error(f"告警触发失败: {e}")

    def _send_notifications(self, alert: Dict[str, Any]):
        """发送通知"""
        for channel_name, channel in self.notification_channels.items():
            if not channel.get('enabled', False):
                continue

            try:
                if channel['type'] == 'email':
                    self._send_email_notification(alert, channel['config'])
                elif channel['type'] == 'webhook':
                    self._send_webhook_notification(alert, channel['config'])
                elif channel['type'] == 'log':
                    self._send_log_notification(alert)

            except Exception as e:
                logger.error(f"通知发送失败 {channel_name}: {e}")

    def _send_email_notification(self, alert: Dict, config: Dict):
        """发送邮件通知"""
        try:
            # 创建邮件
            msg = MIMEMultipart()
            msg['From'] = config['from_address']
            msg['To'] = config.get('to_addresses', config['from_address'])
            msg['Subject'] = f"[股票告警] {alert['severity'].upper()} - {alert['type']}"

            # 邮件内容
            body = f"""
告警类型: {alert['type']}
严重程度: {alert['severity']}
触发时间: {alert['timestamp']}
{alert['message']}

详细信息:
{json.dumps(alert['data'], indent=2, ensure_ascii=False)}
"""
            msg.attach(MIMEText(body, 'plain', 'utf-8'))

            # 发送邮件
            server = smtplib.SMTP(config['smtp_server'], config['smtp_port'])
            server.starttls()
            server.login(config['username'], config['password'])

            text = msg.as_string()
            server.sendmail(config['from_address'], config.get('to_addresses'), text)
            server.quit()

            logger.info("邮件通知发送成功")

        except Exception as e:
            logger.error(f"邮件通知发送失败: {e}")

    def _send_webhook_notification(self, alert: Dict, config: Dict):
        """发送Webhook通知"""
        try:
            # 准备请求数据
            payload = {
                'alert_type': alert['type'],
                'severity': alert['severity'],
                'timestamp': alert['timestamp'],
                'message': alert['message'],
                'data': alert['data']
            }

            # 发送请求
            response = requests.post(
                config['url'],
                json=payload,
                headers=config.get('headers', {}),
                timeout=10
            )

            if response.status_code == 200:
                logger.info("Webhook通知发送成功")
            else:
                logger.error(f"Webhook通知发送失败: {response.status_code}")

        except Exception as e:
            logger.error(f"Webhook通知发送失败: {e}")

    def _send_log_notification(self, alert: Dict):
        """发送日志通知"""
        log_level = logging.ERROR if alert['severity'] == 'high' else logging.WARNING
        logger.log(log_level, f"告警通知: {alert['message']}")

    def _cleanup_expired_alerts(self):
        """清理过期告警"""
        try:
            # 清理超过24小时的活动告警
            cutoff_time = datetime.now() - timedelta(hours=24)
            self.active_alerts = [
                alert for alert in self.active_alerts
                if datetime.fromisoformat(alert['timestamp']) > cutoff_time
            ]

        except Exception as e:
            logger.error(f"清理过期告警失败: {e}")

    def get_active_alerts(self) -> List[Dict[str, Any]]:
        """获取活动告警"""
        return self.active_alerts.copy()

    def get_alert_history(self, hours: int = 24) -> List[Dict[str, Any]]:
        """获取告警历史"""
        cutoff_time = datetime.now() - timedelta(hours=hours)

        history = [
            alert for alert in self.alert_history
            if datetime.fromisoformat(alert['timestamp']) > cutoff_time
        ]

        return history

    def get_alert_statistics(self) -> Dict[str, Any]:
        """获取告警统计"""
        try:
            # 统计各种类型的告警数量
            alert_counts = {}
            severity_counts = {}

            for alert in self.alert_history[-100:]:  # 最近100条
                alert_type = alert['type']
                severity = alert['severity']

                alert_counts[alert_type] = alert_counts.get(alert_type, 0) + 1
                severity_counts[severity] = severity_counts.get(severity, 0) + 1

            # 计算告警频率
            now = datetime.now()
            recent_alerts = [
                alert for alert in self.alert_history
                if datetime.fromisoformat(alert['timestamp']) > now - timedelta(hours=1)
            ]

            alert_frequency = len(recent_alerts)

            return {
                'total_alerts': len(self.alert_history),
                'active_alerts': len(self.active_alerts),
                'alert_counts': alert_counts,
                'severity_counts': severity_counts,
                'alert_frequency_per_hour': alert_frequency,
                'alert_types': list(alert_counts.keys()),
                'severity_levels': list(severity_counts.keys())
            }

        except Exception as e:
            logger.error(f"获取告警统计失败: {e}")
            return {'error': str(e)}

    def add_custom_rule(self, rule_name: str, rule_config: Dict):
        """添加自定义告警规则"""
        try:
            self.alert_rules[rule_name] = rule_config
            logger.info(f"自定义告警规则已添加: {rule_name}")
        except Exception as e:
            logger.error(f"添加自定义告警规则失败: {e}")

    def remove_rule(self, rule_name: str):
        """删除告警规则"""
        try:
            if rule_name in self.alert_rules:
                del self.alert_rules[rule_name]
                logger.info(f"告警规则已删除: {rule_name}")
            else:
                logger.warning(f"告警规则不存在: {rule_name}")
        except Exception as e:
            logger.error(f"删除告警规则失败: {e}")

    def enable_rule(self, rule_name: str):
        """启用告警规则"""
        try:
            if rule_name in self.alert_rules:
                self.alert_rules[rule_name]['enabled'] = True
                logger.info(f"告警规则已启用: {rule_name}")
            else:
                logger.warning(f"告警规则不存在: {rule_name}")
        except Exception as e:
            logger.error(f"启用告警规则失败: {e}")

    def disable_rule(self, rule_name: str):
        """禁用告警规则"""
        try:
            if rule_name in self.alert_rules:
                self.alert_rules[rule_name]['enabled'] = False
                logger.info(f"告警规则已禁用: {rule_name}")
            else:
                logger.warning(f"告警规则不存在: {rule_name}")
        except Exception as e:
            logger.error(f"禁用告警规则失败: {e}")

    def test_alert(self, alert_type: str, test_data: Dict = None):
        """测试告警"""
        try:
            if test_data is None:
                test_data = {
                    'code': 'TEST001',
                    'name': '测试股票',
                    'change_pct': 5.0,
                    'volume_ratio': 2.0
                }

            alert = {
                'type': alert_type,
                'code': test_data.get('code', 'TEST'),
                'name': test_data.get('name', '测试'),
                'message': f"[测试] 告警类型: {alert_type}",
                'severity': 'medium',
                'timestamp': datetime.now().isoformat(),
                'data': test_data
            }

            self.trigger_alert(alert)
            logger.info(f"测试告警已触发: {alert_type}")
            return True

        except Exception as e:
            logger.error(f"测试告警失败: {e}")
            return False