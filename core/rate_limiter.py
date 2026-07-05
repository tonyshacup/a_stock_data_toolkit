"""
请求限流器 - IMPLEMENTATION_PLAN.md
实现东财API的防风控机制，避免IP被封禁
"""

import time
import random
import threading
from typing import Dict, Optional, Callable, Any
from datetime import datetime, timedelta
import logging
from collections import defaultdict, deque

from .config import config

logger = logging.getLogger(__name__)

class RateLimiter:
    """请求限流器 - 基于时间的令牌桶算法"""

    def __init__(self, min_interval: float = 1.5, burst_limit: int = 3):
        """
        初始化限流器

        Args:
            min_interval: 最小请求间隔（秒）
            burst_limit: 突发请求限制
        """
        self.min_interval = min_interval
        self.burst_limit = burst_limit
        self.last_call = 0.0
        self.lock = threading.Lock()
        self._call_history = deque(maxlen=100)

    def acquire(self, additional_delay: float = 0.0) -> float:
        """
        获取执行权限

        Args:
            additional_delay: 额外的延迟时间

        Returns:
            float: 实际等待时间
        """
        with self.lock:
            now = time.time()

            # 计算需要等待的时间
            elapsed = now - self.last_call
            required_wait = max(0, self.min_interval - elapsed)
            total_wait = required_wait + additional_delay

            if total_wait > 0:
                # 添加随机抖动，避免固定间隔
                jitter = random.uniform(0.1, 0.5)
                total_wait += jitter
                time.sleep(total_wait)

            self.last_call = time.time()
            self._call_history.append(self.last_call)

            return total_wait

    def can_proceed(self) -> bool:
        """检查是否可以继续请求"""
        with self.lock:
            elapsed = time.time() - self.last_call
            return elapsed >= self.min_interval

class TokenBucket:
    """令牌桶算法实现"""

    def __init__(self, capacity: int, refill_rate: float):
        """
        初始化令牌桶

        Args:
            capacity: 桶容量
            refill_rate: 令牌填充速率（个/秒）
        """
        self.capacity = capacity
        self.refill_rate = refill_rate
        self.tokens = capacity
        self.last_refill = time.time()
        self.lock = threading.Lock()

    def consume(self, tokens: int = 1) -> bool:
        """
        消耗令牌

        Args:
            tokens: 需要的令牌数量

        Returns:
            bool: 是否成功消耗
        """
        with self.lock:
            # 填充令牌
            now = time.time()
            elapsed = now - self.last_refill
            new_tokens = elapsed * self.refill_rate
            self.tokens = min(self.capacity, self.tokens + new_tokens)
            self.last_refill = now

            # 检查是否有足够令牌
            if self.tokens >= tokens:
                self.tokens -= tokens
                return True
            return False

class AdaptiveRateLimiter:
    """自适应限流器 - 根据成功率动态调整"""

    def __init__(self, base_interval: float = 1.5):
        self.base_interval = base_interval
        self.current_interval = base_interval
        self.success_count = 0
        self.error_count = 0
        self.total_requests = 0
        self.lock = threading.Lock()
        self.last_adjustment = time.time()

    def record_success(self):
        """记录成功请求"""
        with self.lock:
            self.success_count += 1
            self.total_requests += 1
            self._adjust_rate()

    def record_error(self):
        """记录失败请求"""
        with self.lock:
            self.error_count += 1
            self.total_requests += 1
            self._adjust_rate()

    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        with self.lock:
            return {
                'success_count': self.success_count,
                'error_count': self.error_count,
                'total_requests': self.total_requests,
                'current_interval': self.current_interval
            }

    def _adjust_rate(self):
        """根据成功率调整请求频率"""
        now = time.time()

        # 每分钟检查一次
        if now - self.last_adjustment < 60:
            return

        success_rate = self.success_count / self.total_requests if self.total_requests > 0 else 1

        # 根据成功率调整间隔
        if success_rate < 0.8:  # 成功率低于80%，增加间隔
            self.current_interval = self.base_interval * 2
        elif success_rate < 0.9:  # 成功率低于90%，略微增加间隔
            self.current_interval = self.base_interval * 1.5
        else:  # 成功率90%以上，可以略微减少间隔
            self.current_interval = max(0.5, self.base_interval * 0.8)

        # 重置计数
        self.success_count = 0
        self.error_count = 0
        self.total_requests = 0
        self.last_adjustment = now

        logger.info(f"调整请求间隔: {self.current_interval:.2f}s (成功率: {success_rate:.2%})")

    def acquire(self) -> float:
        """获取执行权限"""
        wait_time = self.current_interval - (time.time() - getattr(self, 'last_call', 0))
        if wait_time > 0:
            time.sleep(wait_time + random.uniform(0.1, 0.3))

        self.last_call = time.time()
        return wait_time

class CircuitBreaker:
    """熔断器 - 防止雪崩效应"""

    def __init__(self, failure_threshold: int = 5, recovery_timeout: int = 60):
        """
        初始化熔断器

        Args:
            failure_threshold: 失败阈值
            recovery_timeout: 恢复超时（秒）
        """
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.failure_count = 0
        self.last_failure_time = 0
        self.state = 'CLOSED'  # CLOSED, OPEN, HALF_OPEN
        self.lock = threading.Lock()

    def call(self, func: Callable, *args, **kwargs):
        """执行受保护的函数调用"""
        with self.lock:
            if self.state == 'OPEN':
                if time.time() - self.last_failure_time > self.recovery_timeout:
                    self.state = 'HALF_OPEN'
                else:
                    raise Exception("熔断器开启，请求被拒绝")

        try:
            result = func(*args, **kwargs)

            with self.lock:
                if self.state == 'HALF_OPEN':
                    self.state = 'CLOSED'
                    self.failure_count = 0

            return result

        except Exception as e:
            with self.lock:
                self.failure_count += 1
                self.last_failure_time = time.time()

                if self.failure_count >= self.failure_threshold:
                    self.state = 'OPEN'
                    logger.error(f"熔断器开启，失败次数: {self.failure_count}")

            raise e

class RequestCounter:
    """请求计数器 - 统计和监控"""

    def __init__(self):
        self.counts = defaultdict(int)
        self.errors = defaultdict(int)
        self.response_times = deque(maxlen=1000)
        self.lock = threading.Lock()

    def record_request(self, endpoint: str, success: bool, response_time: float = 0):
        """记录请求"""
        with self.lock:
            self.counts[endpoint] += 1
            if not success:
                self.errors[endpoint] += 1
            if response_time > 0:
                self.response_times.append(response_time)

    def get_stats(self) -> Dict:
        """获取统计信息"""
        with self.lock:
            total_requests = sum(self.counts.values())
            total_errors = sum(self.errors.values())

            avg_response_time = (
                sum(self.response_times) / len(self.response_times)
                if self.response_times else 0
            )

            return {
                'total_requests': total_requests,
                'total_errors': total_errors,
                'error_rate': total_errors / total_requests if total_requests > 0 else 0,
                'avg_response_time': avg_response_time,
                'endpoint_stats': {
                    endpoint: {
                        'requests': count,
                        'errors': self.errors[endpoint],
                        'error_rate': self.errors[endpoint] / count
                    }
                    for endpoint, count in self.counts.items()
                }
            }

# 全局限流器实例
rate_limiter = RateLimiter(
    min_interval=config.get('em_min_interval', 1.5)
)

adaptive_limiter = AdaptiveRateLimiter(
    base_interval=config.get('em_min_interval', 1.5)
)

circuit_breaker = CircuitBreaker()

request_counter = RequestCounter()

# 便捷函数
def get_rate_limiter() -> RateLimiter:
    """获取限流器实例"""
    return rate_limiter

def get_adaptive_limiter() -> AdaptiveRateLimiter:
    """获取自适应限流器实例"""
    return adaptive_limiter

def get_circuit_breaker() -> CircuitBreaker:
    """获取熔断器实例"""
    return circuit_breaker

def get_request_counter() -> RequestCounter:
    """获取请求计数器实例"""
    return request_counter

# 装饰器
def rate_limit(min_interval: float = None):
    """限流装饰器"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            interval = min_interval or config.get('em_min_interval', 1.5)
            time.sleep(interval)  # 简单实现
            return func(*args, **kwargs)
        return wrapper
    return decorator

def protected_request():
    """保护请求的装饰器"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            # 使用熔断器保护
            def protected_func():
                start_time = time.time()

                try:
                    # 使用自适应限流
                    adaptive_limiter.acquire()

                    result = func(*args, **kwargs)

                    # 记录成功
                    request_counter.record_request(
                        func.__name__, True, time.time() - start_time
                    )
                    adaptive_limiter.record_success()

                    return result

                except Exception as e:
                    # 记录失败
                    request_counter.record_request(
                        func.__name__, False, time.time() - start_time
                    )
                    adaptive_limiter.record_error()
                    raise

            # 使用熔断器包装
            return circuit_breaker.call(protected_func)
        return wrapper
    return decorator