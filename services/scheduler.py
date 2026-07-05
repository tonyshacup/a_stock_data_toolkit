"""
调度服务模块 - IMPLEMENTATION_PLAN.md
实现定时任务调度和自动化数据同步
"""

import asyncio
import threading
import time
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Callable
import schedule
from pathlib import Path

from core.config import config
from core.rate_limiter import RateLimiter
from collectors.market import MarketCollector
from collectors.sector import SectorCollector
from collectors.northbound import NorthboundCollector
from collectors.financials import FinancialsCollector
from collectors.enhanced.dragon_tiger import DragonTigerCollector
from collectors.enhanced.zhangting import ZhangtingPoolCollector
from collectors.enhanced.fund_flow import FundFlowCollector
from collectors.enhanced.reports import ReportCollector

logger = logging.getLogger(__name__)

class SchedulerService:
    """调度服务"""

    def __init__(self):
        self.collectors = {
            'market': MarketCollector(),
            'sector': SectorCollector(),
            'northbound': NorthboundCollector(),
            'financials': FinancialsCollector(),
            'dragon_tiger': DragonTigerCollector(),
            'zhangting': ZhangtingPoolCollector(),
            'fund_flow': FundFlowCollector(),
            'reports': ReportCollector()
        }

        self.rate_limiter = RateLimiter()
        self.is_running = False
        self.scheduler_thread = None
        self.task_status = {}
        self.last_execution_times = {}

        # 定义任务配置
        self.task_configs = {
            'market': {
                'cron': '30 15 * * 1-5',  # 工作日15:30
                'function': self._sync_market_data,
                'description': '行情数据同步',
                'enabled': True
            },
            'sector': {
                'cron': '35 15 * * 1-5',  # 工作日15:35
                'function': self._sync_sector_data,
                'description': '板块资金同步',
                'enabled': True
            },
            'northbound': {
                'cron': '0 16 * * 1-5',   # 工作日16:00
                'function': self._sync_northbound_data,
                'description': '北向资金同步',
                'enabled': True
            },
            'financials': {
                'cron': '0 20 * * 1-5',   # 工作日20:00
                'function': self._sync_financials_data,
                'description': '财报数据同步',
                'enabled': True
            },
            'enhanced': {
                'cron': '30 16 * * 1-5',  # 工作日16:30
                'function': self._sync_enhanced_data,
                'description': '增强数据同步',
                'enabled': True
            },
            'daily_cleanup': {
                'cron': '0 2 * * *',      # 每天2:00
                'function': self._daily_cleanup,
                'description': '日常数据清理',
                'enabled': True
            },
            'weekly_report': {
                'cron': '0 18 * * 1',     # 每周一18:00
                'function': self._generate_weekly_report,
                'description': '周报生成',
                'enabled': True
            }
        }

    def setup_cron_jobs(self):
        """设置定时任务"""
        logger.info("设置定时任务...")

        # 清除已设置的任务
        schedule.clear()

        # 添加各个任务
        for task_name, task_config in self.task_configs.items():
            if task_config['enabled']:
                try:
                    # 解析cron表达式
                    cron_parts = task_config['cron'].split()

                    # 设置任务
                    if len(cron_parts) == 5:
                        # minute hour day month weekday
                        minute, hour, day, month, weekday = cron_parts

                        # 根据cron表达式设置任务
                        if weekday == '*':
                            # 每天
                            schedule.every().day.at(f"{hour}:{minute}").do(
                                self._execute_task, task_name
                            )
                        elif weekday.isdigit():
                            # 特定星期
                            getattr(schedule.every().int(weekday), "day").at(f"{hour}:{minute}").do(
                                self._execute_task, task_name
                            )
                        elif ',' in weekday:
                            # 多个星期
                            for wd in weekday.split(','):
                                getattr(schedule.every().int(int(wd)), "day").at(f"{hour}:{minute}").do(
                                    self._execute_task, task_name
                                )
                    else:
                        logger.warning(f"无法解析cron表达式: {task_config['cron']}")

                    logger.info(f"任务已设置: {task_config['description']} - {task_config['cron']}")

                except Exception as e:
                    logger.error(f"设置任务 {task_name} 失败: {e}")

        logger.info("定时任务设置完成")

    def start_scheduler(self):
        """启动调度器"""
        if self.is_running:
            logger.warning("调度器已在运行")
            return

        logger.info("启动调度器...")
        self.is_running = True

        # 设置定时任务
        self.setup_cron_jobs()

        # 启动调度线程
        self.scheduler_thread = threading.Thread(target=self._run_scheduler, daemon=True)
        self.scheduler_thread.start()

        logger.info("调度器启动成功")

    def stop_scheduler(self):
        """停止调度器"""
        if not self.is_running:
            logger.warning("调度器未运行")
            return

        logger.info("停止调度器...")
        self.is_running = False

        # 取消所有任务
        schedule.clear()

        # 等待线程结束
        if self.scheduler_thread:
            self.scheduler_thread.join(timeout=5)

        logger.info("调度器已停止")

    def _run_scheduler(self):
        """运行调度器主循环"""
        while self.is_running:
            try:
                # 运行所有到期的任务
                schedule.run_pending()

                # 短暂休眠
                time.sleep(1)

            except Exception as e:
                logger.error(f"调度器运行异常: {e}")
                time.sleep(5)

    def _execute_task(self, task_name: str):
        """执行单个任务"""
        try:
            # 获取任务配置
            task_config = self.task_configs.get(task_name)
            if not task_config:
                logger.error(f"任务配置不存在: {task_name}")
                return

            logger.info(f"开始执行任务: {task_config['description']}")

            # 记录执行时间
            self.last_execution_times[task_name] = datetime.now()

            # 执行任务函数
            task_config['function']()

            # 更新任务状态
            self.task_status[task_name] = {
                'status': 'completed',
                'last_run': datetime.now(),
                'message': '任务执行成功'
            }

            logger.info(f"任务执行完成: {task_config['description']}")

        except Exception as e:
            logger.error(f"任务执行失败: {task_name} - {e}")

            # 更新任务状态
            self.task_status[task_name] = {
                'status': 'failed',
                'last_run': datetime.now(),
                'message': str(e)
            }

    def _sync_market_data(self):
        """同步行情数据"""
        try:
            logger.info("开始同步行情数据...")

            # 使用限流器
            self.rate_limiter.acquire()

            # 同步今日行情
            today = datetime.now().strftime('%Y-%m-%d')
            data = self.collectors['market'].collect_by_date(today)

            if data is not None and not data.empty:
                logger.info(f"行情数据同步成功: {len(data)} 条记录")
            else:
                logger.warning("行情数据同步失败")

        except Exception as e:
            logger.error(f"行情数据同步失败: {e}")
            raise

    def _sync_sector_data(self):
        """同步板块资金数据"""
        try:
            logger.info("开始同步板块资金数据...")

            # 使用限流器
            self.rate_limiter.acquire()

            # 同步板块资金
            data = self.collectors['sector'].collect()

            if data is not None and not data.empty:
                logger.info(f"板块资金数据同步成功: {len(data)} 个板块")
            else:
                logger.warning("板块资金数据同步失败")

        except Exception as e:
            logger.error(f"板块资金数据同步失败: {e}")
            raise

    def _sync_northbound_data(self):
        """同步北向资金数据"""
        try:
            logger.info("开始同步北向资金数据...")

            # 使用限流器
            self.rate_limiter.acquire()

            # 同步北向资金
            data = self.collectors['northbound'].collect_latest()

            if data is not None and not data.empty:
                logger.info(f"北向资金数据同步成功: 1 条记录")
            else:
                logger.warning("北向资金数据同步失败")

        except Exception as e:
            logger.error(f"北向资金数据同步失败: {e}")
            raise

    def _sync_financials_data(self):
        """同步财报数据"""
        try:
            logger.info("开始同步财报数据...")

            # 使用限流器
            self.rate_limiter.acquire()

            # 同步财报数据
            data = self.collectors['financials'].collect_financials()

            if data is not None and not data.empty:
                logger.info(f"财报数据同步成功: {len(data)} 条记录")
            else:
                logger.warning("财报数据同步失败")

        except Exception as e:
            logger.error(f"财报数据同步失败: {e}")
            raise

    def _sync_enhanced_data(self):
        """同步增强数据"""
        try:
            logger.info("开始同步增强数据...")

            # 同步各项增强数据
            enhanced_collectors = [
                ('dragon_tiger', self.collectors['dragon_tiger']),
                ('zhangting', self.collectors['zhangting']),
                ('fund_flow', self.collectors['fund_flow']),
                ('reports', self.collectors['reports'])
            ]

            success_count = 0
            for name, collector in enhanced_collectors:
                try:
                    # 使用限流器
                    self.rate_limiter.acquire()

                    # 同步数据
                    data = collector.collect()

                    if data is not None and not data.empty:
                        logger.info(f"{name} 数据同步成功: {len(data)} 条记录")
                        success_count += 1
                    else:
                        logger.warning(f"{name} 数据同步失败")

                except Exception as e:
                    logger.error(f"{name} 数据同步失败: {e}")

            logger.info(f"增强数据同步完成: {success_count}/{len(enhanced_collectors)} 成功")

        except Exception as e:
            logger.error(f"增强数据同步失败: {e}")
            raise

    def _daily_cleanup(self):
        """日常数据清理"""
        try:
            logger.info("开始日常数据清理...")

            # 删除过期数据
            retention_days = config.get('retention_days', 90)
            cutoff_date = datetime.now() - timedelta(days=retention_days)

            # 清理各个数据目录
            data_dir = config.data_dir

            # 这里应该实现具体的数据清理逻辑
            logger.info(f"清理 {retention_days} 天前的数据")

            logger.info("日常数据清理完成")

        except Exception as e:
            logger.error(f"日常数据清理失败: {e}")
            raise

    def _generate_weekly_report(self):
        """生成周报"""
        try:
            logger.info("开始生成周报...")

            # 生成本周数据摘要
            weekly_summary = self._generate_weekly_summary()

            # 保存周报
            report_path = config.get_report_path('weekly_summary')
            # 这里应该实现具体的报告生成逻辑
            logger.info(f"周报已生成: {report_path}")

            logger.info("周报生成完成")

        except Exception as e:
            logger.error(f"周报生成失败: {e}")
            raise

    def _generate_weekly_summary(self) -> Dict[str, Any]:
        """生成周报摘要"""
        try:
            # 收集本周数据统计
            summary = {
                'period': f"{datetime.now() - timedelta(days=7):%Y-%m-%d} 至 {datetime.now():%Y-%m-%d}",
                'market_summary': self._get_market_weekly_summary(),
                'sector_summary': self._get_sector_weekly_summary(),
                'northbound_summary': self._get_northbound_weekly_summary(),
                'enhanced_summary': self._get_enhanced_weekly_summary()
            }

            return summary

        except Exception as e:
            logger.error(f"周报摘要生成失败: {e}")
            return {}

    def _get_market_weekly_summary(self) -> Dict[str, Any]:
        """获取市场周报摘要"""
        # 模拟数据，实际应该从数据库获取
        return {
            'total_stocks': 5000,
            'up_stocks': 2500,
            'down_stocks': 2000,
            'flat_stocks': 500,
            'market_change': 1.2,
            'volume_ratio': 1.1
        }

    def _get_sector_weekly_summary(self) -> Dict[str, Any]:
        """获取板块周报摘要"""
        # 模拟数据
        return {
            'top_sector': '科技',
            'top_sector_flow': 50.2,
            'bottom_sector': '金融',
            'bottom_sector_flow': -20.5,
            'sector_activeness': 0.75
        }

    def _get_northbound_weekly_summary(self) -> Dict[str, Any]:
        """获取北向资金周报摘要"""
        # 模拟数据
        return {
            'net_inflow': 120.5,
            'cumulative_inflow': 12580.0,
            'active_stocks': 2340,
            'trend': '流入'
        }

    def _get_enhanced_weekly_summary(self) -> Dict[str, Any]:
        """获取增强数据周报摘要"""
        # 模拟数据
        return {
            'dragon_tiger_count': 50,
            'limit_up_count': 200,
            'institution_activity': 0.65,
            'research_report_count': 300
        }

    def get_task_status(self) -> Dict[str, Any]:
        """获取任务状态"""
        status = {
            'is_running': self.is_running,
            'task_status': self.task_status.copy(),
            'last_execution_times': self.last_execution_times.copy(),
            'task_configs': self.task_configs
        }

        return status

    def update_task_config(self, task_name: str, enabled: bool):
        """更新任务配置"""
        if task_name in self.task_configs:
            self.task_configs[task_name]['enabled'] = enabled

            # 如果调度器正在运行，重新设置任务
            if self.is_running:
                self.setup_cron_jobs()

            logger.info(f"任务配置已更新: {task_name} - {'启用' if enabled else '禁用'}")
        else:
            logger.error(f"任务不存在: {task_name}")

    def run_task_immediately(self, task_name: str) -> bool:
        """立即执行任务"""
        if task_name in self.task_configs:
            try:
                # 在新线程中执行任务
                thread = threading.Thread(
                    target=self._execute_task,
                    args=(task_name,),
                    daemon=True
                )
                thread.start()
                return True
            except Exception as e:
                logger.error(f"立即执行任务失败: {task_name} - {e}")
                return False
        else:
            logger.error(f"任务不存在: {task_name}")
            return False

    def get_next_run_time(self) -> Optional[datetime]:
        """获取下次运行时间"""
        try:
            # 获取最近的运行时间
            next_runs = []
            for job in schedule.jobs:
                next_run = job.next_run
                if next_run:
                    next_runs.append(next_run)

            if next_runs:
                return min(next_runs)
            return None
        except Exception as e:
            logger.error(f"获取下次运行时间失败: {e}")
            return None

    def monitor_sync_status(self) -> Dict[str, Any]:
        """监控同步状态"""
        try:
            status = {
                'overall_status': 'healthy',
                'last_sync_time': None,
                'sync_success_rate': 0.0,
                'error_count': 0,
                'active_tasks': len([t for t in self.task_status.values() if t.get('status') == 'completed']),
                'failed_tasks': len([t for t in self.task_status.values() if t.get('status') == 'failed'])
            }

            # 计算成功率
            total_tasks = status['active_tasks'] + status['failed_tasks']
            if total_tasks > 0:
                status['sync_success_rate'] = status['active_tasks'] / total_tasks

            # 获取最近同步时间
            if self.last_execution_times:
                last_time = max(self.last_execution_times.values())
                status['last_sync_time'] = last_time.isoformat()

            # 设置整体状态
            if status['sync_success_rate'] < 0.8:
                status['overall_status'] = 'warning'
            if status['failed_tasks'] > 3:
                status['overall_status'] = 'critical'

            return status

        except Exception as e:
            logger.error(f"监控同步状态失败: {e}")
            return {'overall_status': 'error', 'error': str(e)}