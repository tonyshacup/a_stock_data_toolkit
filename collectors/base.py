"""
数据采集器基类 - IMPLEMENTATION_PLAN.md
提供所有采集器的通用功能，包括防风控、数据验证、错误处理等
"""

from abc import ABC, abstractmethod
import time
import random
import logging
from typing import Dict, Any, Optional, List, Union
import pandas as pd
from datetime import datetime, timedelta

from core.config import config
from core.storage import StorageEngine
from core.rate_limiter import (
    RateLimiter, AdaptiveRateLimiter, CircuitBreaker,
    get_request_counter, protected_request
)
from processors.validator import DataValidator

logger = logging.getLogger(__name__)

class BaseCollector(ABC):
    """数据采集器基类"""

    def __init__(self, name: str):
        """
        初始化采集器

        Args:
            name: 采集器名称
        """
        self.name = name
        self.config = config
        self.storage = StorageEngine()
        self.validator = DataValidator()

        # 限流器
        self.rate_limiter = RateLimiter(
            min_interval=self.config.get('em_min_interval', 1.5)
        )

        # 自适应限流器
        self.adaptive_limiter = AdaptiveRateLimiter(
            base_interval=self.config.get('em_min_interval', 1.5)
        )

        # 熔断器
        self.circuit_breaker = CircuitBreaker(
            failure_threshold=5,
            recovery_timeout=60
        )

        # 请求计数器
        self.request_counter = get_request_counter()

        # 采集统计
        self.stats = {
            'total_attempts': 0,
            'successful_requests': 0,
            'failed_requests': 0,
            'total_data_points': 0,
            'last_success_time': None,
            'last_error_time': None
        }

    @abstractmethod
    def collect(self, **kwargs) -> Optional[pd.DataFrame]:
        """
        采集数据 - 子类必须实现

        Args:
            **kwargs: 采集参数

        Returns:
            DataFrame: 采集的数据
        """
        pass

    def collect_with_retry(self, max_retries: int = 3, **kwargs) -> Optional[pd.DataFrame]:
        """
        带重试机制的采集

        Args:
            max_retries: 最大重试次数
            **kwargs: 采集参数

        Returns:
            DataFrame: 采集的数据
        """
        for attempt in range(max_retries + 1):
            try:
                # 使用熔断器保护
                result = self.circuit_breaker.call(self._collect_wrapper, **kwargs)

                if result is not None and not result.empty:
                    self.stats['successful_requests'] += 1
                    self.stats['last_success_time'] = datetime.now()
                    return result
                else:
                    logger.warning(f"{self.name} 采集返回空数据")

            except Exception as e:
                self.stats['failed_requests'] += 1
                self.stats['last_error_time'] = datetime.now()

                if attempt < max_retries:
                    wait_time = self._calculate_retry_wait(attempt)
                    logger.warning(f"{self.name} 采集失败，{wait_time}秒后重试 (尝试 {attempt + 1}/{max_retries})")
                    time.sleep(wait_time)
                else:
                    logger.error(f"{self.name} 采集失败，已达最大重试次数: {e}")

        return None

    def _collect_wrapper(self, **kwargs) -> Optional[pd.DataFrame]:
        """采集包装器，包含限流和验证"""
        self.stats['total_attempts'] += 1

        # 使用自适应限流
        self.adaptive_limiter.acquire()

        # 执行采集
        start_time = time.time()
        try:
            data = self._collect_data(**kwargs)

            # 记录请求统计
            response_time = time.time() - start_time
            self.request_counter.record_request(self.name, True, response_time)

            if data is not None and not data.empty:
                # 验证数据
                validation_result = self._validate_data(data)
                if validation_result['valid']:
                    # 记录成功
                    self.adaptive_limiter.record_success()
                    self.stats['total_data_points'] += len(data)

                    logger.info(f"{self.name} 采集成功: {len(data)} 条数据")
                    return data
                else:
                    logger.warning(f"{self.name} 数据验证失败: {validation_result['errors']}")

        except Exception as e:
            response_time = time.time() - start_time
            self.request_counter.record_request(self.name, False, response_time)
            self.adaptive_limiter.record_error()
            logger.error(f"{self.name} 采集异常: {e}")
            raise

        return None

    @abstractmethod
    def _collect_data(self, **kwargs) -> Optional[pd.DataFrame]:
        """
        实际的数据采集逻辑 - 子类实现

        Args:
            **kwargs: 采集参数

        Returns:
            DataFrame: 采集的数据
        """
        pass

    def _validate_data(self, data: pd.DataFrame) -> Dict[str, Any]:
        """
        验证采集的数据

        Args:
            data: 要验证的数据

        Returns:
            Dict: 验证结果
        """
        if data is None or data.empty:
            return {'valid': False, 'errors': ['数据为空']}

        # 根据不同数据类型调用相应的验证器
        if self.name == 'market':
            return self.validator.validate_market_data(data)
        elif self.name == 'sector_fund':
            return self.validator.validate_sector_data(data)
        elif self.name == 'northbound':
            return self.validator.validate_northbound_data(data)
        elif self.name == 'financials':
            return self.validator.validate_financials(data)
        elif self.name.startswith('enhanced/'):
            data_type = self.name.split('/')[1]
            return self.validator.validate_enhanced_data(data, data_type)
        else:
            return {'valid': True, 'errors': [], 'warnings': []}

    def _calculate_retry_wait(self, attempt: int) -> float:
        """
        计算重试等待时间（指数退避）

        Args:
            attempt: 当前尝试次数

        Returns:
            float: 等待时间（秒）
        """
        base_wait = 1
        max_wait = 30
        wait_time = min(base_wait * (2 ** attempt), max_wait)
        # 添加随机抖动
        wait_time += random.uniform(0.5, 2.0)
        return wait_time

    def save_data(self, data: pd.DataFrame, date: str,
                 metadata: Optional[Dict] = None) -> bool:
        """
        保存采集的数据

        Args:
            data: 要保存的数据
            date: 日期
            metadata: 元数据

        Returns:
            bool: 是否保存成功
        """
        try:
            # 验证数据
            validation_result = self._validate_data(data)
            if not validation_result['valid']:
                logger.error(f"{self.name} 数据验证失败，保存取消")
                return False

            # 保存数据
            success = self.storage.save(self.name, data, date, metadata=metadata)
            if success:
                logger.info(f"{self.name} 数据保存成功: {date}")
                return True
            else:
                logger.error(f"{self.name} 数据保存失败")
                return False

        except Exception as e:
            logger.error(f"{self.name} 数据保存异常: {e}")
            return False

    def should_collect(self, data_type: str) -> bool:
        """
        判断是否应该采集该类型数据

        Args:
            data_type: 数据类型

        Returns:
            bool: 是否应该采集
        """
        # 检查是否是交易日
        if not self.config.is_trading_day():
            logger.info(f"非交易日，跳过 {data_type} 采集")
            return False

        # 检查更新时间
        update_time = self.config.get_next_update_time(data_type)
        if update_time:
            now = datetime.now()
            if now < update_time:
                logger.info(f"{data_type} 更新时间未到，等待到 {update_time}")
                return False

        return True

    def get_stats(self) -> Dict[str, Any]:
        """
        获取采集统计信息

        Returns:
            Dict: 统计信息
        """
        return {
            'name': self.name,
            'stats': self.stats.copy(),
            'request_stats': self.request_counter.get_stats()
        }

    def reset_stats(self):
        """重置统计信息"""
        self.stats = {
            'total_attempts': 0,
            'successful_requests': 0,
            'failed_requests': 0,
            'total_data_points': 0,
            'last_success_time': None,
            'last_error_time': None
        }

class BatchCollector(BaseCollector):
    """批量数据采集器"""

    def __init__(self, name: str, batch_size: int = 100):
        """
        初始化批量采集器

        Args:
            name: 采集器名称
            batch_size: 批量大小
        """
        super().__init__(name)
        self.batch_size = batch_size

    def collect_batch(self, items: List[Any], max_workers: int = 4) -> List[pd.DataFrame]:
        """
        批量采集数据

        Args:
            items: 要采集的项目列表
            max_workers: 最大并发数

        Returns:
            List[pd.DataFrame]: 采集结果列表
        """
        from concurrent.futures import ThreadPoolExecutor, as_completed

        results = []

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # 分批提交任务
            batches = [items[i:i + self.batch_size]
                      for i in range(0, len(items), self.batch_size)]

            future_to_batch = {
                executor.submit(self._collect_batch, batch): batch
                for batch in batches
            }

            # 收集结果
            for future in as_completed(future_to_batch):
                batch = future_to_batch[future]
                try:
                    batch_results = future.result()
                    results.extend(batch_results)
                    logger.info(f"批量采集完成: {len(batch)} 个项目，得到 {len(batch_results)} 个结果")
                except Exception as e:
                    logger.error(f"批量采集失败: {batch}, 错误: {e}")

        return results

    def _collect_batch(self, items: List[Any]) -> List[pd.DataFrame]:
        """批量采集单个批次"""
        results = []
        for item in items:
            try:
                data = self.collect_single(item)
                if data is not None and not data.empty:
                    results.append(data)
            except Exception as e:
                logger.warning(f"单个项目采集失败: {item}, 错误: {e}")
        return results

    @abstractmethod
    def collect_single(self, item: Any) -> Optional[pd.DataFrame]:
        """
        采集单个项目 - 子类实现

        Args:
            item: 项目

        Returns:
            DataFrame: 采集的数据
        """
        pass

class ScheduledCollector(BaseCollector):
    """定时采集器"""

    def __init__(self, name: str, schedule_config: Dict[str, Any]):
        """
        初始化定时采集器

        Args:
            name: 采集器名称
            schedule_config: 定时配置
        """
        super().__init__(name)
        self.schedule_config = schedule_config

    def is_scheduled_time(self) -> bool:
        """
        检查是否是预定的采集时间

        Returns:
            bool: 是否是预定时间
        """
        now = datetime.now()

        # 检查星期几
        weekday = now.weekday()
        weekdays = self.schedule_config.get('weekdays', [0, 1, 2, 3, 4])  # 默认周一到周五
        if weekday not in weekdays:
            return False

        # 检查时间范围
        start_time = self.schedule_config.get('start_time', '09:00')
        end_time = self.schedule_config.get('end_time', '16:00')

        try:
            start_hour, start_min = map(int, start_time.split(':'))
            end_hour, end_min = map(int, end_time.split(':'))

            current_time = now.time()
            start_dt = now.replace(hour=start_hour, minute=start_min, second=0, microsecond=0)
            end_dt = now.replace(hour=end_hour, minute=end_min, second=0, microsecond=0)

            return start_dt <= now <= end_dt

        except Exception as e:
            logger.error(f"检查定时时间失败: {e}")
            return False