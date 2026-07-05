"""
统一配置管理模块 - IMPLEMENTATION_PLAN.md
提供统一的配置管理，支持多种配置源
"""

import os
from pathlib import Path
from typing import Dict, Any, Optional
import json
import yaml
from datetime import datetime

class ConfigManager:
    """统一配置管理器"""

    def __init__(self, config_file: str = "config.yaml"):
        self.config_file = Path(config_file)
        self.config = self._load_config()
        self._setup_paths()

    def _load_config(self) -> Dict[str, Any]:
        """加载配置，支持多种配置源"""
        # 默认配置
        default_config = {
            # 基础路径配置
            "base_dir": str(Path.home() / "a_stock_data_toolkit"),
            "data_dir": "data",
            "logs_dir": "logs",
            "reports_dir": "reports",

            # API配置
            "user_agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",

            # 东财防风控配置
            "em_min_interval": 1.5,  # 两次请求最小间隔(秒)
            "em_max_retries": 3,     # 最大重试次数
            "em_timeout": 15,         # 请求超时时间(秒)

            # 数据保留策略
            "retention_days": 90,    # 数据保留天数
            "max_daily_files": 120,   # 每个数据类型最多保留文件数

            # 更新计划配置
            "update_times": {
                "market": "15:30",      # 全市场行情：收盘后更新
                "sector_fund": "15:35", # 板块资金流：收盘后更新
                "northbound": "16:00",  # 北向资金：收盘后更新
                "financials": "20:00",  # 季度财报：晚上更新
                "enhanced": "16:30"     # 增强数据：收盘后更新
            },

            # 数据源配置
            "data_sources": {
                "market": {
                    "primary": "mootdx",
                    "fallback": "tencent"
                },
                "sector_fund": {
                    "primary": "eastmoney"
                },
                "northbound": {
                    "primary": "hsgt"
                }
            },

            # 缓存配置
            "cache": {
                "enabled": True,
                "ttl": 3600,  # 缓存时间(秒)
                "max_size": 1000
            },

            # 监控配置
            "monitoring": {
                "enabled": True,
                "log_level": "INFO",
                "alert_threshold": {
                    "error_rate": 0.05,
                    "response_time": 5000  # 毫秒
                }
            },

            # Web界面配置
            "web": {
                "host": "0.0.0.0",
                "port": 8000,
                "debug": False
            }
        }

        # 如果配置文件存在，加载并合并
        if self.config_file.exists():
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    if self.config_file.suffix in ['.yaml', '.yml']:
                        file_config = yaml.safe_load(f)
                    else:
                        file_config = json.load(f)
                    default_config.update(file_config)
            except Exception as e:
                print(f"警告: 配置文件加载失败 {e}, 使用默认配置")

        return default_config

    def _setup_paths(self):
        """设置路径"""
        self.base_dir = Path(self.config.get("base_dir"))
        self.data_dir = self.base_dir / self.config.get("data_dir")
        self.logs_dir = self.base_dir / self.config.get("logs_dir")
        self.reports_dir = self.base_dir / self.config.get("reports_dir")

        # 创建目录
        for dir_path in [self.base_dir, self.data_dir, self.logs_dir, self.reports_dir]:
            dir_path.mkdir(parents=True, exist_ok=True)

    def get(self, key: str, default=None):
        """获取配置值，支持嵌套键（如：'data_sources.market.primary'）"""
        keys = key.split('.')
        value = self.config

        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default

        return value

    def set(self, key: str, value: Any, save: bool = True):
        """设置配置值"""
        keys = key.split('.')
        config = self.config

        # 遍历到倒数第二个键
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]

        # 设置值
        config[keys[-1]] = value

        if save:
            self._save_config()

    def _save_config(self):
        """保存配置到文件"""
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                if self.config_file.suffix in ['.yaml', '.yml']:
                    yaml.dump(self.config, f, default_flow_style=False,
                            allow_unicode=True, indent=2)
                else:
                    json.dump(self.config, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"配置保存失败: {e}")

    def get_data_path(self, data_type: str, date: str = None) -> Path:
        """获取数据文件路径"""
        if date:
            return self.data_dir / data_type / f"{data_type}_{date}.parquet"
        else:
            return self.data_dir / data_type

    def get_log_path(self, log_name: str) -> Path:
        """获取日志文件路径"""
        return self.logs_dir / f"{log_name}.log"

    def get_report_path(self, report_name: str) -> Path:
        """获取报表文件路径"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        return self.reports_dir / f"{report_name}_{timestamp}.html"

    def is_trading_day(self, date: datetime = None) -> bool:
        """判断是否是交易日"""
        if date is None:
            date = datetime.now()

        # 周末不是交易日
        if date.weekday() >= 5:
            return False

        # TODO: 可以添加节假日判断
        return True

    def get_next_update_time(self, data_type: str) -> Optional[datetime]:
        """获取下次更新时间"""
        update_time = self.get(f"update_times.{data_type}")
        if not update_time:
            return None

        today = datetime.now()
        try:
            hour, minute = map(int, update_time.split(':'))
            update_dt = today.replace(hour=hour, minute=minute, second=0, microsecond=0)

            # 如果更新时间已过，安排到明天
            if update_dt < today:
                update_dt += timedelta(days=1)

            return update_dt
        except:
            return None

# 全局配置实例
config = ConfigManager()

# 便捷函数
def get_config() -> ConfigManager:
    """获取配置实例"""
    return config

def set_config(key: str, value: Any):
    """设置配置"""
    config.set(key, value)