"""
涨停板池数据采集器 - IMPLEMENTATION_PLAN.md
采集每日涨停板股票池数据
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
import time
import json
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

class ZhangtingPoolCollector(BaseCollector):
    """涨停板池数据采集器"""

    def __init__(self):
        super().__init__('enhanced/zhangting')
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

    def collect(self, date: Optional[str] = None, limit_type: str = 'all') -> Optional[pd.DataFrame]:
        """
        采集涨停板池数据

        Args:
            date: 日期，格式为 YYYY-MM-DD
            limit_type: 涨停类型 ('all'-全部, '10'-10%, '20'-20%)

        Returns:
            DataFrame: 涨停板池数据
        """
        if not self.should_collect('enhanced'):
            return None

        if REQUESTS_AVAILABLE and self.em_session:
            return self._collect_from_eastmoney(date, limit_type)
        else:
            logger.error("东方财富API不可用，无法采集涨停板池数据")
            return None

    def _collect_from_eastmoney(self, date: Optional[str] = None, limit_type: str = 'all') -> Optional[pd.DataFrame]:
        """
        从东方财富API采集涨停板池数据

        Args:
            date: 日期
            limit_type: 涨停类型

        Returns:
            DataFrame: 涨停板池数据
        """
        try:
            # 获取今日数据
            if date is None:
                date = datetime.now().strftime('%Y-%m-%d')

            # 东方财富涨停板池API
            url = "https://datacenter-web.eastmoney.com/api/data/v1/get"

            # 构建参数
            params = {
                "sortColumns": "ZDF",
                "sortOrder": "desc",
                "pageSize": "500",
                "pageNumber": "1",
                "reportName": "RPT_DAILYBILLBOARD_LIMITLIST",
                "quoteColumns": "ALL",
                "filter": f"(TRADEDATE='{date}')"
            }

            # 添加涨停类型过滤
            if limit_type == '10':
                params["filter"] += f" AND (ZDF=10)"
            elif limit_type == '20':
                params["filter"] += f" AND (ZDF=20)"
            else:
                params["filter"] += f" AND (ZDF IN (10,20))"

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
            df = self._preprocess_zhangting_data(df, date)

            return df

        except Exception as e:
            logger.error(f"从东方财富采集涨停板池失败: {e}")
            return None

    def _preprocess_zhangting_data(self, df: pd.DataFrame, date: str) -> pd.DataFrame:
        """
        预处理涨停板池数据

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
            'CLOSEPRICE': 'close_price',      # 收盘价
            'OPENPRICE': 'open_price',        # 开盘价
            'HIGHPRICE': 'high_price',        # 最高价
            'LOWPRICE': 'low_price',          # 最低价
            'ZDF': 'limit_pct',              # 涨跌幅
            'LIMITUP': 'limit_up',            # 涨停标记
            'TURNOVER': 'turnover_rate',      # 换手率
            'TURNOVERRATE': 'turnover_ratio', # 换手率(另一种)
            'BOARDNAME': 'board_name',        # 所属板块
            'TRADEDATE': 'trade_date',        # 交易日期
            'EXCHANGECODE': 'exchange',      # 交易所
            'MARKETCAP': 'market_cap',        # 总市值
            'FLOATMKTCAP': 'float_market_cap', # 流通市值
            'VOLUME': 'volume',               # 成交量
            'AMOUNT': 'amount'               # 成交额
        }

        # 重命名列
        df = df.rename(columns={k: v for k, v in column_mapping.items() if k in df.columns})

        # 提取股票代码
        if 'secucode' in df.columns:
            df['code'] = df['secucode'].str.extract(r'(\d{6})')[0]

        # 数据类型转换
        numeric_fields = ['close_price', 'open_price', 'high_price', 'low_price',
                         'limit_pct', 'limit_up', 'turnover_rate', 'turnover_ratio',
                         'market_cap', 'float_market_cap', 'volume', 'amount']

        for field in numeric_fields:
            if field in df.columns:
                df[field] = pd.to_numeric(df[field], errors='coerce')

        # 添加日期字段
        df['trade_date'] = date

        # 计算涨停类型
        if 'limit_pct' in df.columns:
            df['limit_type'] = df['limit_pct'].apply(
                lambda x: '20cm' if x == 20 else '10cm' if x == 10 else 'other'
            )

        # 标准化数据
        if 'market_cap' in df.columns:
            # 市值单位转换为亿元
            df['market_cap_yuan'] = df['market_cap']
            df['market_cap'] = df['market_cap'] / 100000000

        if 'amount' in df.columns:
            # 成交额单位转换为亿元
            df['amount_yuan'] = df['amount']
            df['amount'] = df['amount'] / 100000000

        # 数据清洗
        if 'code' in df.columns:
            # 确保股票代码格式正确
            df['code'] = df['code'].str.zfill(6)

            # 去除无效数据
            df = df.dropna(subset=['code', 'name'])

        # 去重
        if 'code' in df.columns and 'trade_date' in df.columns:
            df = df.drop_duplicates(subset=['code', 'trade_date'])

        return df

    def collect_historical(self, start_date: str, end_date: str) -> pd.DataFrame:
        """
        采集历史涨停板池数据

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
                    logger.info(f"采集涨停板池: {date_str}, {len(daily_data)} 只股票")
            else:
                logger.info(f"跳过非交易日: {date_str}")

            current_date += timedelta(days=1)

        if all_data:
            # 合并数据
            result = pd.concat(all_data, ignore_index=True)
            logger.info(f"涨停板池历史数据采集完成: {len(result)} 条记录")
            return result
        else:
            logger.warning("没有采集到涨停板池数据")
            return pd.DataFrame()

    def get_limit_statistics(self, date: str = None) -> Dict[str, Any]:
        """
        获取涨停统计

        Args:
            date: 日期，默认为最新

        Returns:
            Dict: 涨停统计信息
        """
        try:
            if date is None:
                df = self.collect()
            else:
                df = self.collect(date)

            if df is None or df.empty:
                return {'error': '无法获取涨停数据'}

            # 统计涨停类型
            if 'limit_type' in df.columns:
                limit_stats = df['limit_type'].value_counts().to_dict()
            else:
                limit_stats = {}

            # 统计板块分布
            if 'board_name' in df.columns:
                board_stats = df['board_name'].value_counts().head(10).to_dict()
            else:
                board_stats = {}

            summary = {
                'date': date or datetime.now().strftime('%Y-%m-%d'),
                'total_stocks': len(df),
                'limit_10cm': limit_stats.get('10cm', 0),
                'limit_20cm': limit_stats.get('20cm', 0),
                'limit_other': limit_stats.get('other', 0),
                'total_amount': df['amount_yuan'].sum() if 'amount_yuan' in df.columns else 0,
                'avg_turnover': df['turnover_rate'].mean() if 'turnover_rate' in df.columns else 0,
                'top_boards': board_stats,
                'top_stocks': df.nlargest(10, 'amount')[['name', 'amount', 'limit_pct']].to_dict('records') if 'amount' in df.columns else []
            }

            return summary

        except Exception as e:
            logger.error(f"获取涨停统计失败: {e}")
            return {'error': str(e)}

    def get_consecutive_limit(self, days: int = 3) -> pd.DataFrame:
        """
        获取连续涨停股票

        Args:
            days: 连续天数

        Returns:
            DataFrame: 连续涨停股票
        """
        try:
            # 获取最近30天的数据
            end_date = datetime.now()
            start_date = end_date - timedelta(days=30)

            df = self.collect_historical(
                start_date.strftime('%Y-%m-%d'),
                end_date.strftime('%Y-%m-%d')
            )

            if df is None or df.empty:
                return pd.DataFrame()

            # 按股票分组统计涨停次数
            limit_count = df[df['limit_pct'] >= 10].groupby('code').agg({
                'name': 'first',
                'trade_date': 'count',
                'amount': 'sum',
                'limit_pct': 'max'
            }).rename(columns={
                'trade_date': 'limit_days',
                'amount': 'total_amount',
                'limit_pct': 'max_limit_pct'
            }).reset_index()

            # 筛选连续涨停
            consecutive_stocks = limit_count[limit_count['limit_days'] >= days].sort_values('limit_days', ascending=False)

            logger.info(f"找到 {len(consecutive_stocks)} 只连续{days}天涨停的股票")

            return consecutive_stocks

        except Exception as e:
            logger.error(f"获取连续涨停失败: {e}")
            return pd.DataFrame()

    def get_board_hotspots(self, date: str = None) -> pd.DataFrame:
        """
        获取板块热点

        Args:
            date: 日期，默认为最新

        Returns:
            DataFrame: 板块热点
        """
        try:
            if date is None:
                df = self.collect()
            else:
                df = self.collect(date)

            if df is None or df.empty or 'board_name' not in df.columns:
                return pd.DataFrame()

            # 按板块统计
            board_stats = df.groupby('board_name').agg({
                'code': 'count',
                'amount': 'sum',
                'amount_yuan': 'sum'
            }).rename(columns={
                'code': 'stock_count',
                'amount': 'total_amount',
                'amount_yuan': 'total_amount_yuan'
            }).reset_index()

            # 计算板块强度
            board_stats['board_strength'] = board_stats['stock_count'] * board_stats['total_amount_yuan'] / 1000000

            # 排序
            board_stats = board_stats.sort_values('board_strength', ascending=False)

            logger.info(f"找到 {len(board_stats)} 个板块热点")

            return board_stats

        except Exception as e:
            logger.error(f"获取板块热点失败: {e}")
            return pd.DataFrame()

    def get_limit_breakdown(self, date: str = None) -> pd.DataFrame:
        """
        获取涨停结构分析

        Args:
            date: 日期，默认为最新

        Returns:
            DataFrame: 涨停结构分析
        """
        try:
            if date is None:
                df = self.collect()
            else:
                df = self.collect(date)

            if df is None or df.empty:
                return pd.DataFrame()

            # 涨停结构分析
            breakdown = pd.DataFrame()

            # 1. 按涨幅分类
            if 'limit_pct' in df.columns:
                breakdown['by_limit_pct'] = pd.cut(
                    df['limit_pct'],
                    bins=[0, 9.5, 9.9, 10.1, 20.1],
                    labels=['接近涨停', '涨停', '一字涨停', '20cm涨停']
                ).value_counts().to_dict()

            # 2. 按换手率分类
            if 'turnover_rate' in df.columns:
                turnover_breakdown = pd.cut(
                    df['turnover_rate'],
                    bins=[0, 5, 15, 30, 100],
                    labels=['低换手', '中换手', '高换手', '爆量']
                ).value_counts().to_dict()
                breakdown['by_turnover'] = turnover_breakdown

            # 3. 按市值分类
            if 'market_cap' in df.columns:
                market_breakdown = pd.cut(
                    df['market_cap'],
                    bins=[0, 50, 100, 500, 1000, float('inf')],
                    labels=['小市值', '中小市值', '中市值', '大市值', '超大市值']
                ).value_counts().to_dict()
                breakdown['by_market_cap'] = market_breakdown

            return pd.DataFrame([breakdown])

        except Exception as e:
            logger.error(f"获取涨停结构分析失败: {e}")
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
        limit_type = kwargs.get('limit_type', 'all')

        return self._collect_from_eastmoney(date, limit_type)