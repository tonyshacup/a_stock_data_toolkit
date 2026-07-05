"""
北向资金数据采集器 - IMPLEMENTATION_PLAN.md
采集沪深港通北向资金流向数据
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
import time
import json
import logging
from pathlib import Path

from collectors.base import BaseCollector
from core.config import config

logger = logging.getLogger(__name__)

try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False
    logger.warning("requests 不可用")

class NorthboundCollector(BaseCollector):
    """北向资金数据采集器"""

    def __init__(self):
        super().__init__('northbound')
        self.em_session = None
        self.cache_dir = Path.home() / '.tradingagents' / 'cache'
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._init_em_session()

    def _init_em_session(self):
        """初始化东方财富会话"""
        if REQUESTS_AVAILABLE:
            self.em_session = requests.Session()
            self.em_session.headers.update({
                "User-Agent": config.get('user_agent'),
                "Referer": "https://data.eastmoney.com/"
            })

    def collect(self, date: Optional[str] = None, refresh_cache: bool = False) -> Optional[pd.DataFrame]:
        """
        采集北向资金数据

        Args:
            date: 日期，格式为 YYYY-MM-DD
            refresh_cache: 是否刷新缓存

        Returns:
            DataFrame: 北向资金数据
        """
        if not self.should_collect('northbound'):
            return None

        if REQUESTS_AVAILABLE and self.em_session:
            return self._collect_from_eastmoney(date, refresh_cache)
        else:
            logger.error("东方财富API不可用，无法采集北向资金数据")
            return None

    def _collect_from_eastmoney(self, date: Optional[str] = None, refresh_cache: bool = False) -> Optional[pd.DataFrame]:
        """
        从东方财富API采集北向资金数据

        Args:
            date: 日期
            refresh_cache: 是否刷新缓存

        Returns:
            DataFrame: 北向资金数据
        """
        try:
            # 获取今日数据
            if date is None:
                date = datetime.now().strftime('%Y-%m-%d')

            # 检查缓存
            cache_file = self.cache_dir / f"northbound_{date}.csv"
            if not refresh_cache and cache_file.exists():
                logger.info(f"使用缓存数据: {cache_file}")
                return self._load_cache_data(cache_file)

            # 东方财富北向资金API
            url = "https://datacenter-web.eastmoney.com/api/data/v1/get"

            # 构建参数 - 沪深港通资金流向
            params = {
                "sortColumns": "NETBUYAMT",
                "sortOrder": "desc",
                "pageSize": "500",
                "pageNumber": "1",
                "reportName": "RPT_DAILYBILLBOARD_HSGT",
                "quoteColumns": "ALL",
                "filter": f"(TRADEDATE='{date}')"
            }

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
            df = self._preprocess_northbound_data(df, date)

            # 保存缓存
            self._save_cache_data(df, cache_file)

            return df

        except Exception as e:
            logger.error(f"从东方财富采集北向资金失败: {e}")
            return None

    def _preprocess_northbound_data(self, df: pd.DataFrame, date: str) -> pd.DataFrame:
        """
        预处理北向资金数据

        Args:
            df: 原始数据
            date: 日期

        Returns:
            DataFrame: 处理后的数据
        """
        # 重命名列
        column_mapping = {
            'SECUCODE': 'secucode',           # 证券代码
            'SECURITYNAME_ABBR': 'name',      # 证券简称
            'CLOSEPRICE': 'price',            # 收盘价
            'CHGRATE': 'change_pct',          # 涨跌幅
            'TURNOVER': 'turnover_rate',      # 换手率
            'TURNOVERRATE': 'turnover_ratio', # 换手率（另一种）
            'MARKETCAP': 'market_cap',        # 总市值
            'FLOATMKTCAP': 'float_market_cap', # 流通市值
            'NORTHSHARES': 'northbound_shares', # 北向持股
            'NORTHAMT': 'northbound_amount',  # 北向金额
            'NETBUYAMT': 'net_buy_amount',    # 净买入额
            'NETBUYRATE': 'net_buy_rate',     # 净买入占比
            'TRADEDATE': 'trade_date'         # 交易日期
        }

        # 重命名列
        df = df.rename(columns={k: v for k, v in column_mapping.items() if k in df.columns})

        # 提取股票代码
        if 'secucode' in df.columns:
            df['code'] = df['secucode'].str.extract(r'(\d{6})')[0]

        # 数据类型转换
        numeric_fields = ['price', 'change_pct', 'turnover_rate', 'turnover_ratio',
                         'market_cap', 'float_market_cap', 'northbound_shares',
                         'northbound_amount', 'net_buy_amount', 'net_buy_rate']

        for field in numeric_fields:
            if field in df.columns:
                df[field] = pd.to_numeric(df[field], errors='coerce')

        # 添加日期字段
        df['date'] = date

        # 计算北向持股占比
        if 'northbound_shares' in df.columns and 'float_market_cap' in df.columns:
            df['northbound_ratio'] = (df['northbound_shares'] * df['price']) / df['float_market_cap']

        # 标准化数据
        if 'market_cap' in df.columns:
            # 市值单位转换为亿元
            df['market_cap_yuan'] = df['market_cap']
            df['market_cap'] = df['market_cap'] / 100000000

        if 'northbound_amount' in df.columns:
            # 北向金额单位转换为亿元
            df['northbound_amount_yuan'] = df['northbound_amount']
            df['northbound_amount'] = df['northbound_amount'] / 100000000

        if 'net_buy_amount' in df.columns:
            # 净买入额单位转换为亿元
            df['net_buy_amount_yuan'] = df['net_buy_amount']
            df['net_buy_amount'] = df['net_buy_amount'] / 100000000

        # 数据清洗
        if 'code' in df.columns:
            # 确保股票代码格式正确
            df['code'] = df['code'].str.zfill(6)

            # 去除无效数据
            df = df.dropna(subset=['code', 'name'])

        # 去重
        if 'code' in df.columns and 'date' in df.columns:
            df = df.drop_duplicates(subset=['code', 'date'])

        return df

    def _load_cache_data(self, cache_file: Path) -> Optional[pd.DataFrame]:
        """加载缓存数据"""
        try:
            df = pd.read_csv(cache_file)
            # 确保日期格式正确
            if 'date' in df.columns:
                df['date'] = pd.to_datetime(df['date']).dt.strftime('%Y-%m-%d')
            return df
        except Exception as e:
            logger.error(f"加载缓存数据失败: {e}")
            return None

    def _save_cache_data(self, df: pd.DataFrame, cache_file: Path):
        """保存缓存数据"""
        try:
            df.to_csv(cache_file, index=False, encoding='utf-8-sig')
            logger.info(f"缓存数据已保存: {cache_file}")
        except Exception as e:
            logger.error(f"保存缓存数据失败: {e}")

    def collect_historical(self, start_date: str, end_date: str) -> pd.DataFrame:
        """
        采集历史北向资金数据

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
                    logger.info(f"采集北向资金: {date_str}, {len(daily_data)} 只股票")
            else:
                logger.info(f"跳过非交易日: {date_str}")

            current_date += timedelta(days=1)

        if all_data:
            # 合并数据
            result = pd.concat(all_data, ignore_index=True)
            logger.info(f"北向资金历史数据采集完成: {len(result)} 条记录")
            return result
        else:
            logger.warning("没有采集到北向资金数据")
            return pd.DataFrame()

    def get_summary(self, date: str = None) -> Dict[str, Any]:
        """
        获取北向资金摘要

        Args:
            date: 日期，默认为最新

        Returns:
            Dict: 摘要信息
        """
        try:
            if date is None:
                df = self.collect()
            else:
                df = self.collect(date)

            if df is None or df.empty:
                return {'error': '无法获取北向资金数据'}

            # 计算摘要
            summary = {
                'date': date or datetime.now().strftime('%Y-%m-%d'),
                'total_stocks': len(df),
                'total_shares': float(df['northbound_shares'].sum()) if 'northbound_shares' in df.columns else 0,
                'total_amount': float(df['northbound_amount'].sum()) if 'northbound_amount' in df.columns else 0,
                'total_net_buy': float(df['net_buy_amount'].sum()) if 'net_buy_amount' in df.columns else 0,
                'buy_count': len(df[df['net_buy_amount'] > 0]) if 'net_buy_amount' in df.columns else 0,
                'sell_count': len(df[df['net_buy_amount'] < 0]) if 'net_buy_amount' in df.columns else 0,
                'avg_amount': float(df['northbound_amount'].mean()) if 'northbound_amount' in df.columns else 0,
                'top_stocks': df.nlargest(5, 'northbound_amount')[['name', 'northbound_amount']].to_dict('records') if 'northbound_amount' in df.columns else []
            }

            return summary

        except Exception as e:
            logger.error(f"获取北向资金摘要失败: {e}")
            return {'error': str(e)}

    def get_top_holdings(self, n: int = 10) -> pd.DataFrame:
        """
        获取北向资金重仓股

        Args:
            n: 返回数量

        Returns:
            DataFrame: 重仓股数据
        """
        try:
            df = self.collect()
            if df is None or df.empty:
                return pd.DataFrame()

            if 'northbound_amount' in df.columns:
                return df.nlargest(n, 'northbound_amount')[['code', 'name', 'northbound_amount', 'northbound_ratio']]
            else:
                return pd.DataFrame()

        except Exception as e:
            logger.error(f"获取重仓股失败: {e}")
            return pd.DataFrame()

    def get_net_buy_summary(self, date: str = None) -> Dict[str, Any]:
        """
        获取净买入摘要

        Args:
            date: 日期

        Returns:
            Dict: 净买入摘要
        """
        try:
            if date is None:
                df = self.collect()
            else:
                df = self.collect(date)

            if df is None or df.empty or 'net_buy_amount' not in df.columns:
                return {'error': '无法获取净买入数据'}

            # 计算净买入统计
            net_buy_summary = {
                'total_net_buy': float(df['net_buy_amount'].sum()),
                'buy_amount': float(df[df['net_buy_amount'] > 0]['net_buy_amount'].sum()),
                'sell_amount': float(df[df['net_buy_amount'] < 0]['net_buy_amount'].sum()),
                'buy_stocks': len(df[df['net_buy_amount'] > 0]),
                'sell_stocks': len(df[df['net_buy_amount'] < 0]),
                'avg_net_buy': float(df['net_buy_amount'].mean()),
                'top_net_buy': df.nlargest(5, 'net_buy_amount')[['name', 'net_buy_amount']].to_dict('records'),
                'top_net_sell': df.nsmallest(5, 'net_buy_amount')[['name', 'net_buy_amount']].to_dict('records')
            }

            return net_buy_summary

        except Exception as e:
            logger.error(f"获取净买入摘要失败: {e}")
            return {'error': str(e)}

    def get_historical_summary(self, days: int = 30) -> pd.DataFrame:
        """
        获取历史北向资金汇总

        Args:
            days: 最近天数

        Returns:
            DataFrame: 历史汇总
        """
        try:
            end_date = datetime.now()
            start_date = end_date - timedelta(days=days)

            df = self.collect_historical(
                start_date.strftime('%Y-%m-%d'),
                end_date.strftime('%Y-%m-%d')
            )

            if df is None or df.empty:
                return pd.DataFrame()

            # 按日期汇总
            daily_summary = df.groupby('date').agg({
                'northbound_amount': 'sum',
                'net_buy_amount': 'sum',
                'code': 'count'
            }).reset_index()

            # 重命名列
            daily_summary = daily_summary.rename(columns={
                'northbound_amount': 'total_amount',
                'net_buy_amount': 'total_net_buy',
                'code': 'stock_count'
            })

            # 添加日期格式化
            daily_summary['date'] = pd.to_datetime(daily_summary['date']).dt.strftime('%Y-%m-%d')

            return daily_summary

        except Exception as e:
            logger.error(f"获取历史汇总失败: {e}")
            return pd.DataFrame()

    def _collect_data(self, **kwargs) -> Optional[pd.DataFrame]:
        """
        实际的数据采集逻辑

        Args:
            **kwargs: 采集参数

        Returns:
            DataFrame: 采集的数据
        """
        date = kwargs.get('date')
        refresh_cache = kwargs.get('refresh_cache', False)

        return self._collect_from_eastmoney(date, refresh_cache)