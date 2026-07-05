"""
板块资金流数据采集器 - IMPLEMENTATION_PLAN.md
采集行业和概念板块的资金流向数据
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
import time
import json
import re
import logging

from collectors.base import BaseCollector
from core.config import config

logger = logging.getLogger(__name__)

try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False
    logger.warning("requests 不可用")

class SectorCollector(BaseCollector):
    """板块资金流数据采集器"""

    def __init__(self):
        super().__init__('sector_fund')
        self.em_session = None
        self._init_em_session()

    def _init_em_session(self):
        """初始化东方财富会话"""
        if REQUESTS_AVAILABLE:
            self.em_session = requests.Session()
            self.em_session.headers.update({
                "User-Agent": config.get('user_agent'),
                "Referer": "https://data.eastmoney.com/"
            })

    def collect(self, date: Optional[str] = None, industry_only: bool = False) -> Optional[pd.DataFrame]:
        """
        采集板块资金流数据

        Args:
            date: 日期，格式为 YYYY-MM-DD
            industry_only: 是否只采集行业板块

        Returns:
            DataFrame: 板块资金流数据
        """
        if not self.should_collect('sector_fund'):
            return None

        if REQUESTS_AVAILABLE and self.em_session:
            return self._collect_from_eastmoney(date, industry_only)
        else:
            logger.error("东方财富API不可用，无法采集板块资金流数据")
            return None

    def _collect_from_eastmoney(self, date: Optional[str] = None, industry_only: bool = False) -> Optional[pd.DataFrame]:
        """
        从东方财富API采集数据

        Args:
            date: 日期
            industry_only: 是否只采集行业板块

        Returns:
            DataFrame: 板块资金流数据
        """
        try:
            # 获取今日数据
            if date is None:
                date = datetime.now().strftime('%Y-%m-%d')

            # 东方财富板块资金流API
            url = "https://datacenter-web.eastmoney.com/api/data/v1/get"

            # 构建参数
            params = {
                "sortColumns": "NETINFLOW",
                "sortOrder": "desc",
                "pageSize": "1000",
                "pageNumber": "1",
                "reportName": "RPT_DAILYBILLBOARD_BOARD",
                "quoteColumns": "ALL",
                "filter": f"(DATE='{date}')"
            }

            # 添加板块类型过滤
            if industry_only:
                params["filter"] += f" AND (BOARDTYPE='1')"  # 1表示行业板块
            else:
                params["filter"] += f" AND (BOARDTYPE IN ('1','2'))"  # 1行业, 2概念

            # 发送请求
            response = self.em_session.get(url, params=params, timeout=15)
            response.encoding = 'utf-8'

            if response.status_code != 200:
                logger.error(f"东方财富API请求失败: {response.status_code}")
                return None

            # 解析JSON响应
            data = response.json()
            if data.get('result') is None or not data['result'].get('data'):
                logger.warning(f"东方财富API返回空数据: {date}")
                return None

            # 转换为DataFrame
            df = pd.DataFrame(data['result']['data'])

            # 数据预处理
            df = self._preprocess_sector_data(df, date)

            return df

        except Exception as e:
            logger.error(f"从东方财富采集板块资金流失败: {e}")
            return None

    def _preprocess_sector_data(self, df: pd.DataFrame, date: str) -> pd.DataFrame:
        """
        预处理板块资金流数据

        Args:
            df: 原始数据
            date: 日期

        Returns:
            DataFrame: 处理后的数据
        """
        # 重命名列
        column_mapping = {
            'BOARDNAME': 'name',              # 板块名称
            'BOARDTYPE': 'type',              # 板块类型 (1行业, 2概念)
            'CLOSEPRICE': 'close_price',      # 收盘价
            'CHGRATE': 'change_pct',          # 涨跌幅
            'ZDF': 'limit_up',                # 涨停
            'ZDF01': 'limit_down',            # 跌停
            'BUYVOL': 'buy_volume',           # 买盘量
            'SELVOL': 'sell_volume',          # 卖盘量
            'BUYAMT': 'buy_amount',           # 买盘额
            'SELAMT': 'sell_amount',          # 卖盘额
            'NETVOL': 'net_volume',           # 净流量
            'NETAMT': 'net_amount',           # 净额
            'BOARDID': 'board_id',           # 板块ID
            'ZQNUM': 'stock_count'            # 股票数量
        }

        # 重命名列
        df = df.rename(columns={k: v for k, v in column_mapping.items() if k in df.columns})

        # 添加日期字段
        df['date'] = date

        # 数据类型转换
        numeric_fields = ['close_price', 'change_pct', 'limit_up', 'limit_down',
                         'buy_volume', 'sell_volume', 'buy_amount', 'sell_amount',
                         'net_volume', 'net_amount', 'stock_count']

        for field in numeric_fields:
            if field in df.columns:
                df[field] = pd.to_numeric(df[field], errors='coerce')

        # 计算净流入 = 买盘额 - 卖盘额
        if 'buy_amount' in df.columns and 'sell_amount' in df.columns:
            df['net_inflow'] = df['buy_amount'] - df['sell_amount']
        elif 'net_amount' in df.columns:
            df['net_inflow'] = df['net_amount']

        # 标准化板块类型
        if 'type' in df.columns:
            df['type'] = df['type'].map({'1': '行业', '2': '概念'})
            df['type'] = df['type'].fillna('未知')

        # 数据清洗
        if 'net_inflow' in df.columns:
            # 去除异常值
            df = df[df['net_inflow'].between(-1e9, 1e9)]  # ±10亿

        # 去重
        df = df.drop_duplicates(subset=['name', 'date'])

        return df

    def collect_historical(self, start_date: str, end_date: str) -> pd.DataFrame:
        """
        采集历史板块资金流数据

        Args:
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            DataFrame: 历史数据
        """
        all_data = []

        # 生成日期列表
        current_date = datetime.strptime(start_date, '%Y-%m-%d')
        end_date_dt = datetime.strptime(end_date, '%Y-%m-%d')

        while current_date <= end_date_dt:
            date_str = current_date.strftime('%Y-%m-%d')

            # 检查是否是交易日
            if config.is_trading_day(current_date):
                # 采集当日数据
                daily_data = self.collect(date_str)
                if daily_data is not None and not daily_data.empty:
                    all_data.append(daily_data)
                    logger.info(f"采集板块资金流: {date_str}, {len(daily_data)} 个板块")
            else:
                logger.info(f"跳过非交易日: {date_str}")

            current_date += timedelta(days=1)

        if all_data:
            # 合并数据
            result = pd.concat(all_data, ignore_index=True)
            logger.info(f"板块资金流历史数据采集完成: {len(result)} 条记录")
            return result
        else:
            logger.warning("没有采集到板块资金流数据")
            return pd.DataFrame()

    def get_top_sectors(self, n: int = 10, direction: str = 'inflow', date: str = None) -> pd.DataFrame:
        """
        获取板块排行榜

        Args:
            n: 返回数量
            direction: 'inflow' 或 'outflow'
            date: 日期，默认为最新

        Returns:
            DataFrame: 排行榜数据
        """
        try:
            if date is None:
                # 获取最新数据
                df = self.collect()
            else:
                # 获取指定日期数据
                df = self.collect(date)

            if df is None or df.empty:
                return pd.DataFrame()

            if direction == 'inflow':
                return df.nlargest(n, 'net_inflow')
            else:
                return df.nsmallest(n, 'net_inflow')

        except Exception as e:
            logger.error(f"获取板块排行榜失败: {e}")
            return pd.DataFrame()

    def get_sector_stocks(self, sector_name: str) -> pd.DataFrame:
        """
        获取板块成分股

        Args:
            sector_name: 板块名称

        Returns:
            DataFrame: 成分股数据
        """
        try:
            # 东方财富板块成分股API
            url = "https://datacenter-web.eastmoney.com/api/data/v1/get"
            params = {
                "sortColumns": "SORT",
                "sortOrder": "asc",
                "pageSize": "1000",
                "pageNumber": "1",
                "reportName": "RPT_DAILYBILLBOARD_BOARDDETAIL",
                "filter": f"(BOARDNAME='{sector_name}')"
            }

            response = self.em_session.get(url, params=params, timeout=15)
            response.encoding = 'utf-8'

            if response.status_code == 200:
                data = response.json()
                if data.get('result') and data['result'].get('data'):
                    df = pd.DataFrame(data['result']['data'])
                    return self._preprocess_sector_stocks(df)
            else:
                logger.error(f"获取板块成分股失败: {response.status_code}")

            return pd.DataFrame()

        except Exception as e:
            logger.error(f"获取板块成分股异常: {e}")
            return pd.DataFrame()

    def _preprocess_sector_stocks(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        预处理板块成分股数据

        Args:
            df: 原始数据

        Returns:
            DataFrame: 处理后的数据
        """
        # 重命名列
        column_mapping = {
            'SECURITYCODE': 'code',           # 股票代码
            'SECURITYNAME_ABBR': 'name',      # 股票名称
            'CLOSEPRICE': 'price',            # 收盘价
            'CHGRATE': 'change_pct',          # 涨跌幅
            'RANK': 'rank',                  # 排名
            'BOARDNAME': 'board_name'         # 所属板块
        }

        df = df.rename(columns={k: v for k, v in column_mapping.items() if k in df.columns})

        # 数据类型转换
        if 'price' in df.columns:
            df['price'] = pd.to_numeric(df['price'], errors='coerce')
        if 'change_pct' in df.columns:
            df['change_pct'] = pd.to_numeric(df['change_pct'], errors='coerce')

        return df

    def _collect_data(self, **kwargs) -> Optional[pd.DataFrame]:
        """
        实际的数据采集逻辑

        Args:
            **kwargs: 采集参数

        Returns:
            DataFrame: 采集的数据
        """
        date = kwargs.get('date')
        industry_only = kwargs.get('industry_only', False)

        return self._collect_from_eastmoney(date, industry_only)