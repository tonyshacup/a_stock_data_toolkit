"""
数据同步服务 - IMPLEMENTATION_PLAN.md
提供异步数据同步和批量处理功能
"""

import asyncio
import threading
import time
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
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

class SyncService:
    """数据同步服务"""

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
        self.is_syncing = False
        self.sync_thread = None
        self.sync_queue = []
        self.sync_results = {}
        self.sync_history = []

        # 同步配置
        self.sync_config = {
            'max_workers': 4,
            'timeout_per_task': 300,
            'retry_count': 3,
            'batch_size': 50
        }

    async def sync_market_data(self, date: str = None) -> Dict[str, Any]:
        """同步市场数据"""
        try:
            if date is None:
                date = datetime.now().strftime('%Y-%m-%d')

            logger.info(f"开始同步市场数据: {date}")

            # 使用限流器
            await asyncio.get_event_loop().run_in_executor(
                None, self.rate_limiter.acquire
            )

            # 同步数据
            data = self.collectors['market'].collect_by_date(date)

            result = {
                'type': 'market',
                'date': date,
                'success': data is not None and not data.empty,
                'count': len(data) if data is not None else 0,
                'timestamp': datetime.now().isoformat(),
                'error': None if data is not None else "获取数据失败"
            }

            self.sync_results['market'] = result
            self.sync_history.append(result)

            if result['success']:
                logger.info(f"市场数据同步成功: {len(data)} 条记录")
            else:
                logger.error(f"市场数据同步失败: {result['error']}")

            return result

        except Exception as e:
            logger.error(f"市场数据同步异常: {e}")
            result = {
                'type': 'market',
                'date': date,
                'success': False,
                'count': 0,
                'timestamp': datetime.now().isoformat(),
                'error': str(e)
            }
            self.sync_results['market'] = result
            self.sync_history.append(result)
            return result

    async def sync_all_data(self, date: str = None) -> Dict[str, Any]:
        """同步所有数据"""
        if self.is_syncing:
            return {'error': '同步正在进行中'}

        self.is_syncing = True
        self.sync_results.clear()

        try:
            if date is None:
                date = datetime.now().strftime('%Y-%m-%d')

            logger.info(f"开始同步所有数据: {date}")

            # 创建同步任务
            tasks = [
                ('market', self.sync_market_data, date),
                ('sector', self.sync_sector_data),
                ('northbound', self.sync_northbound_data),
                ('financials', self.sync_financials_data),
                ('enhanced', self.sync_enhanced_data)
            ]

            # 使用线程池并行执行
            results = {}
            with ThreadPoolExecutor(max_workers=self.sync_config['max_workers']) as executor:
                future_to_task = {
                    executor.submit(
                        lambda f, *args: asyncio.get_event_loop().run_in_executor(None, f, *args),
                        task_func, *task_args
                    ): task_name
                    for task_name, task_func, *task_args in tasks
                }

                for future in as_completed(future_to_task):
                    task_name = future_to_task[future]
                    try:
                        result = await future
                        results[task_name] = result
                        logger.info(f"{task_name} 同步完成: {result['success']}")
                    except Exception as e:
                        logger.error(f"{task_name} 同步失败: {e}")
                        results[task_name] = {
                            'type': task_name,
                            'success': False,
                            'count': 0,
                            'timestamp': datetime.now().isoformat(),
                            'error': str(e)
                        }

            # 计算汇总结果
            success_count = sum(1 for r in results.values() if r['success'])
            total_count = len(results)

            summary = {
                'date': date,
                'total_tasks': total_count,
                'success_tasks': success_count,
                'success_rate': success_count / total_count if total_count > 0 else 0,
                'timestamp': datetime.now().isoformat(),
                'details': results
            }

            logger.info(f"数据同步完成: {success_count}/{total_count}")

            return summary

        except Exception as e:
            logger.error(f"数据同步异常: {e}")
            return {'error': str(e)}
        finally:
            self.is_syncing = False

    async def sync_sector_data(self) -> Dict[str, Any]:
        """同步板块数据"""
        try:
            logger.info("开始同步板块数据")

            # 使用限流器
            await asyncio.get_event_loop().run_in_executor(
                None, self.rate_limiter.acquire
            )

            # 同步数据
            data = self.collectors['sector'].collect()

            result = {
                'type': 'sector',
                'success': data is not None and not data.empty,
                'count': len(data) if data is not None else 0,
                'timestamp': datetime.now().isoformat(),
                'error': None if data is not None else "获取数据失败"
            }

            self.sync_results['sector'] = result
            self.sync_history.append(result)

            if result['success']:
                logger.info(f"板块数据同步成功: {len(data)} 个板块")
            else:
                logger.error(f"板块数据同步失败: {result['error']}")

            return result

        except Exception as e:
            logger.error(f"板块数据同步异常: {e}")
            result = {
                'type': 'sector',
                'success': False,
                'count': 0,
                'timestamp': datetime.now().isoformat(),
                'error': str(e)
            }
            self.sync_results['sector'] = result
            self.sync_history.append(result)
            return result

    async def sync_northbound_data(self) -> Dict[str, Any]:
        """同步北向资金数据"""
        try:
            logger.info("开始同步北向资金数据")

            # 使用限流器
            await asyncio.get_event_loop().run_in_executor(
                None, self.rate_limiter.acquire
            )

            # 同步数据
            data = self.collectors['northbound'].collect_latest()

            result = {
                'type': 'northbound',
                'success': data is not None and not data.empty,
                'count': len(data) if data is not None else 0,
                'timestamp': datetime.now().isoformat(),
                'error': None if data is not None else "获取数据失败"
            }

            self.sync_results['northbound'] = result
            self.sync_history.append(result)

            if result['success']:
                logger.info(f"北向资金数据同步成功: {len(data)} 条记录")
            else:
                logger.error(f"北向资金数据同步失败: {result['error']}")

            return result

        except Exception as e:
            logger.error(f"北向资金数据同步异常: {e}")
            result = {
                'type': 'northbound',
                'success': False,
                'count': 0,
                'timestamp': datetime.now().isoformat(),
                'error': str(e)
            }
            self.sync_results['northbound'] = result
            self.sync_history.append(result)
            return result

    async def sync_financials_data(self) -> Dict[str, Any]:
        """同步财报数据"""
        try:
            logger.info("开始同步财报数据")

            # 使用限流器
            await asyncio.get_event_loop().run_in_executor(
                None, self.rate_limiter.acquire
            )

            # 同步数据
            data = self.collectors['financials'].collect_financials()

            result = {
                'type': 'financials',
                'success': data is not None and not data.empty,
                'count': len(data) if data is not None else 0,
                'timestamp': datetime.now().isoformat(),
                'error': None if data is not None else "获取数据失败"
            }

            self.sync_results['financials'] = result
            self.sync_history.append(result)

            if result['success']:
                logger.info(f"财报数据同步成功: {len(data)} 条记录")
            else:
                logger.error(f"财报数据同步失败: {result['error']}")

            return result

        except Exception as e:
            logger.error(f"财报数据同步异常: {e}")
            result = {
                'type': 'financials',
                'success': False,
                'count': 0,
                'timestamp': datetime.now().isoformat(),
                'error': str(e)
            }
            self.sync_results['financials'] = result
            self.sync_history.append(result)
            return result

    async def sync_enhanced_data(self) -> Dict[str, Any]:
        """同步增强数据"""
        try:
            logger.info("开始同步增强数据")

            # 同步各项增强数据
            enhanced_collectors = [
                ('dragon_tiger', self.collectors['dragon_tiger']),
                ('zhangting', self.collectors['zhangting']),
                ('fund_flow', self.collectors['fund_flow']),
                ('reports', self.collectors['reports'])
            ]

            results = {}
            success_count = 0

            for name, collector in enhanced_collectors:
                try:
                    # 使用限流器
                    await asyncio.get_event_loop().run_in_executor(
                        None, self.rate_limiter.acquire
                    )

                    # 同步数据
                    data = collector.collect()

                    result = {
                        'type': name,
                        'success': data is not None and not data.empty,
                        'count': len(data) if data is not None else 0,
                        'timestamp': datetime.now().isoformat(),
                        'error': None if data is not None else "获取数据失败"
                    }

                    results[name] = result
                    self.sync_history.append(result)

                    if result['success']:
                        logger.info(f"{name} 数据同步成功: {len(data)} 条记录")
                        success_count += 1
                    else:
                        logger.error(f"{name} 数据同步失败: {result['error']}")

                except Exception as e:
                    logger.error(f"{name} 数据同步异常: {e}")
                    result = {
                        'type': name,
                        'success': False,
                        'count': 0,
                        'timestamp': datetime.now().isoformat(),
                        'error': str(e)
                    }
                    results[name] = result
                    self.sync_history.append(result)

            # 计算汇总
            summary = {
                'type': 'enhanced',
                'success': success_count > 0,
                'sub_tasks': len(enhanced_collectors),
                'success_sub_tasks': success_count,
                'details': results,
                'timestamp': datetime.now().isoformat()
            }

            self.sync_results['enhanced'] = summary
            self.sync_history.append(summary)

            logger.info(f"增强数据同步完成: {success_count}/{len(enhanced_collectors)}")

            return summary

        except Exception as e:
            logger.error(f"增强数据同步异常: {e}")
            result = {
                'type': 'enhanced',
                'success': False,
                'count': 0,
                'timestamp': datetime.now().isoformat(),
                'error': str(e)
            }
            self.sync_results['enhanced'] = result
            self.sync_history.append(result)
            return result

    def get_sync_status(self) -> Dict[str, Any]:
        """获取同步状态"""
        return {
            'is_syncing': self.is_syncing,
            'sync_results': self.sync_results.copy(),
            'queue_length': len(self.sync_queue),
            'last_sync_time': self.sync_history[-1]['timestamp'] if self.sync_history else None
        }

    def get_sync_history(self, hours: int = 24) -> List[Dict[str, Any]]:
        """获取同步历史"""
        cutoff_time = datetime.now() - timedelta(hours=hours)

        history = [
            sync for sync in self.sync_history
            if datetime.fromisoformat(sync['timestamp']) > cutoff_time
        ]

        return history

    def add_sync_task(self, task_type: str, params: Dict = None):
        """添加同步任务到队列"""
        task = {
            'type': task_type,
            'params': params or {},
            'timestamp': datetime.now().isoformat(),
            'status': 'pending'
        }

        self.sync_queue.append(task)
        logger.info(f"同步任务已添加到队列: {task_type}")

    def process_sync_queue(self):
        """处理同步队列"""
        if not self.sync_queue or self.is_syncing:
            return

        while self.sync_queue:
            task = self.sync_queue.pop(0)
            task['status'] = 'processing'

            try:
                # 根据任务类型执行同步
                if task['type'] == 'market':
                    asyncio.run(self.sync_market_data(task['params'].get('date')))
                elif task['type'] == 'all':
                    asyncio.run(self.sync_all_data(task['params'].get('date')))
                elif task['type'] == 'sector':
                    asyncio.run(self.sync_sector_data())
                elif task['type'] == 'northbound':
                    asyncio.run(self.sync_northbound_data())
                elif task['type'] == 'financials':
                    asyncio.run(self.sync_financials_data())
                elif task['type'] == 'enhanced':
                    asyncio.run(self.sync_enhanced_data())

                task['status'] = 'completed'
                logger.info(f"同步任务完成: {task['type']}")

            except Exception as e:
                task['status'] = 'failed'
                task['error'] = str(e)
                logger.error(f"同步任务失败: {task['type']} - {e}")

    def auto_sync_schedule(self):
        """自动同步调度"""
        while True:
            try:
                # 检查是否需要同步
                now = datetime.now()

                # 工作日15:30同步行情
                if now.weekday() < 5 and now.hour == 15 and now.minute >= 30:
                    if not any(task['type'] == 'market' and task['status'] == 'processing'
                              for task in self.sync_history[-5:]):
                        self.add_sync_task('market')

                # 工作日16:00同步北向资金
                if now.weekday() < 5 and now.hour == 16 and now.minute == 0:
                    if not any(task['type'] == 'northbound' and task['status'] == 'processing'
                              for task in self.sync_history[-5:]):
                        self.add_sync_task('northbound')

                # 每日2:00清理旧数据
                if now.hour == 2 and now.minute == 0:
                    self.add_sync_task('cleanup')

                # 休眠1分钟
                time.sleep(60)

            except Exception as e:
                logger.error(f"自动同步调度异常: {e}")
                time.sleep(60)

    def start_auto_sync(self):
        """启动自动同步"""
        if self.sync_thread and self.sync_thread.is_alive():
            logger.warning("自动同步已在运行")
            return

        logger.info("启动自动同步...")
        self.sync_thread = threading.Thread(target=self.auto_sync_schedule, daemon=True)
        self.sync_thread.start()

    def stop_auto_sync(self):
        """停止自动同步"""
        if self.sync_thread and self.sync_thread.is_alive():
            logger.info("停止自动同步...")
            # 线程是daemon的，会自动退出
        else:
            logger.warning("自动同步未运行")

    def get_sync_summary(self) -> Dict[str, Any]:
        """获取同步摘要"""
        if not self.sync_history:
            return {'error': '暂无同步历史'}

        # 统计最近24小时的数据
        recent_history = self.get_sync_history(24)

        total_syncs = len(recent_history)
        success_syncs = sum(1 for sync in recent_history if sync['success'])

        # 按类型统计
        type_stats = {}
        for sync in recent_history:
            sync_type = sync.get('type', 'unknown')
            if sync_type not in type_stats:
                type_stats[sync_type] = {'total': 0, 'success': 0}

            type_stats[sync_type]['total'] += 1
            if sync['success']:
                type_stats[sync_type]['success'] += 1

        return {
            'total_syncs': total_syncs,
            'success_syncs': success_syncs,
            'success_rate': success_syncs / total_syncs if total_syncs > 0 else 0,
            'type_statistics': type_stats,
            'last_sync': self.sync_history[-1] if self.sync_history else None,
            'is_syncing': self.is_syncing
        }