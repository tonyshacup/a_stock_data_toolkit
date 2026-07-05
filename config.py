"""
配置文件 - A股数据工具包
"""

# 基础路径配置
import os
from pathlib import Path

BASE_DIR = Path.home() / "a_stock_data_toolkit"
DATA_DIR = BASE_DIR / "data"
LOGS_DIR = BASE_DIR / "logs"

# 数据子目录
MARKET_DIR = DATA_DIR / "market"        # 全市场行情
SECTOR_DIR = DATA_DIR / "sector_fund"   # 板块资金流
NORTHBOUND_DIR = DATA_DIR / "northbound" # 北向资金
FINANCIALS_DIR = DATA_DIR / "financials" # 季度财报

# 确保目录存在
for dir_path in [BASE_DIR, DATA_DIR, LOGS_DIR, MARKET_DIR, SECTOR_DIR, NORTHBOUND_DIR, FINANCIALS_DIR]:
    dir_path.mkdir(parents=True, exist_ok=True)

# API 配置
USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"

# 东财防封配置
EM_MIN_INTERVAL = 1.5  # 两次请求最小间隔(秒)，批量任务建议调大
EM_SESSION = None  # 在 api.py 中初始化

# 数据保留策略
RETENTION_DAYS = 90  # 数据保留天数
MAX_DAILY_FILES = 120  # 每个数据类型最多保留多少天

# 更新计划配置
UPDATE_TIMES = {
    "market": "15:30",      # 全市场行情：收盘后更新
    "sector_fund": "15:35", # 板块资金流：收盘后更新
    "northbound": "16:00",  # 北向资金：收盘后更新
    "financials": "20:00",  # 季度财报：晚上更新
}