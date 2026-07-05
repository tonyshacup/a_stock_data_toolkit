"""
龙虎榜数据采集器 - IMPLEMENTATION_PLAN.md
采集每日龙虎榜数据，包括机构席位、游资等信息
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

class DragonTigerCollector(BaseCollector):
    """龙虎榜数据采集器"""

    def __init__(self):
        super().__init__('enhanced/dragon_tiger')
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

    def collect(self, trade_date: Optional[str] = None, min_net_buy: float = None) -> Optional[pd.DataFrame]:
        """
        采集龙虎榜数据

        Args:
            trade_date: 交易日期，格式为 YYYY-MM-DD
            min_net_buy: 净买入下限（万元），None不过滤

        Returns:
            DataFrame: 龙虎榜数据
        """
        if not self.should_collect('enhanced'):
            return None

        if REQUESTS_AVAILABLE and self.em_session:
            return self._collect_from_eastmoney(trade_date, min_net_buy)
        else:
            logger.error("东方财富API不可用，无法采集龙虎榜数据")
            return None

    def _collect_from_eastmoney(self, trade_date: Optional[str] = None, min_net_buy: float = None) -> Optional[pd.DataFrame]:
        """
        从东方财富API采集龙虎榜数据

        Args:
            trade_date: 交易日期
            min_net_buy: 净买入下限

        Returns:
            DataFrame: 龙虎榜数据
        """
        try:
            # 获取今日数据
            if trade_date is None:
                trade_date = datetime.now().strftime('%Y-%m-%d')

            # 东方财富龙虎榜API
            url = "https://datacenter-web.eastmoney.com/api/data/v1/get"

            # 构建参数
            params = {
                "sortColumns": "NETBUYAMT",
                "sortOrder": "desc",
                "pageSize": "500",
                "pageNumber": "1",
                "reportName": "RPT_DAILYBILLBOARD_DETAILSNEW",
                "quoteColumns": "ALL",
                "filter": f"(TRADEDATE='{trade_date}')"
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
                logger.warning(f"东方财富API返回空数据: {trade_date}")
                return None

            # 转换为DataFrame
            df = pd.DataFrame(data['result']['data'])

            # 数据预处理
            df = self._preprocess_dragon_tiger_data(df, trade_date)

            # 过滤净买入
            if min_net_buy and 'net_buy_amount' in df.columns:
                df = df[df['net_buy_amount'] >= min_net_buy * 10000]  # 转换为万元

            return df

        except Exception as e:
            logger.error(f"从东方财富采集龙虎榜失败: {e}")
            return None

    def _preprocess_dragon_tiger_data(self, df: pd.DataFrame, trade_date: str) -> pd.DataFrame:
        """
        预处理龙虎榜数据

        Args:
            df: 原始数据
            trade_date: 交易日期

        Returns:
            DataFrame: 处理后的数据
        """
        # 重命名列
        column_mapping = {
            'SECUCODE': 'secucode',           # 证券代码
            'SECURITYNAME_ABBR': 'name',      # 证券简称
            'CLOSEPRICE': 'close_price',      # 收盘价
            'CHGRATE': 'change_pct',          # 涨跌幅
            'LIMITUP': 'limit_up',            # 涨停
            'ZDF': 'limit_times',             # 涨停次数
            'BOARDNAME': 'board_name',        # 所属板块
            'TRADEDATE': 'trade_date',        # 交易日期
            'EXCHANGECODE': 'exchange',       # 交易所
            'BILLBOARDTYPE': 'billboard_type', # 龙虎榜类型
            'OPERATETYPE': 'operation_type',  # 操作类型
            'ENTRUSTNAME': 'entrust_name',    # 委托机构名称
            'ENTRUSTTYPE': 'entrust_type',    # 委托机构类型
            'BUYAMT': 'buy_amount',           # 买入额
            'SELAMT': 'sell_amount',          # 卖出额
            'NETBUYAMT': 'net_buy_amount',    # 净买入额
            'BUYRATIO': 'buy_ratio',         # 买入占比
            'SELRATIO': 'sell_ratio',        # 卖出占比
            'RANK': 'rank'                    # 排名
        }

        # 重命名列
        df = df.rename(columns={k: v for k, v in column_mapping.items() if k in df.columns})

        # 提取股票代码
        if 'secucode' in df.columns:
            df['code'] = df['secucode'].str.extract(r'(\d{6})')[0]

        # 数据类型转换
        numeric_fields = ['close_price', 'change_pct', 'limit_up', 'limit_times',
                         'buy_amount', 'sell_amount', 'net_buy_amount',
                         'buy_ratio', 'sell_ratio']

        for field in numeric_fields:
            if field in df.columns:
                df[field] = pd.to_numeric(df[field], errors='coerce')

        # 添加日期字段
        df['trade_date'] = trade_date

        # 标准化数据
        if 'net_buy_amount' in df.columns:
            # 净买入额单位转换为万元
            df['net_buy_amount_yuan'] = df['net_buy_amount']
            df['net_buy_amount'] = df['net_buy_amount'] / 10000

        if 'buy_amount' in df.columns:
            # 买入额单位转换为万元
            df['buy_amount_yuan'] = df['buy_amount']
            df['buy_amount'] = df['buy_amount'] / 10000

        if 'sell_amount' in df.columns:
            # 卖出额单位转换为万元
            df['sell_amount_yuan'] = df['sell_amount']
            df['sell_amount'] = df['sell_amount'] / 10000

        # 标准化比例
        if 'buy_ratio' in df.columns:
            df['buy_ratio'] = df['buy_ratio'] / 100
        if 'sell_ratio' in df.columns:
            df['sell_ratio'] = df['sell_ratio'] / 100

        # 标准化机构类型
        if 'entrust_type' in df.columns:
            entrust_type_map = {
                '1': '机构专用',
                '2': '机构',
                '3': '游资',
                '4': '散户',
                '5': 'QFII',
                '6': '社保',
                '7': '券商',
                '8': '保险',
                '9': '基金'
            }
            df['entrust_type_name'] = df['entrust_type'].map(entrust_type_map)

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
        采集历史龙虎榜数据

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
                    logger.info(f"采集龙虎榜: {date_str}, {len(daily_data)} 只股票")
            else:
                logger.info(f"跳过非交易日: {date_str}")

            current_date += timedelta(days=1)

        if all_data:
            # 合并数据
            result = pd.concat(all_data, ignore_index=True)
            logger.info(f"龙虎榜历史数据采集完成: {len(result)} 条记录")
            return result
        else:
            logger.warning("没有采集到龙虎榜数据")
            return pd.DataFrame()

    def get_top_stocks(self, n: int = 10, metric: str = 'net_buy_amount') -> pd.DataFrame:
        """
        获取龙虎榜热门股票

        Args:
            n: 返回数量
            metric: 排序指标 ('net_buy_amount', 'buy_amount', 'change_pct')

        Returns:
            DataFrame: 热门股票数据
        """
        try:
            # 获取最近5天的数据
            end_date = datetime.now()
            start_date = end_date - timedelta(days=5)

            df = self.collect_historical(
                start_date.strftime('%Y-%m-%d'),
                end_date.strftime('%Y-%m-%d')
            )

            if df is None or df.empty:
                return pd.DataFrame()

            # 按指标排序
            if metric in df.columns:
                return df.nlargest(n, metric)
            else:
                return df.nlargest(n, 'net_buy_amount')

        except Exception as e:
            logger.error(f"获取热门股票失败: {e}")
            return pd.DataFrame()

    def get_institution_activity(self, date: str = None) -> Dict[str, Any]:
        """
        获取机构活动情况

        Args:
            date: 日期，默认为最新

        Returns:
            Dict: 机构活动摘要
        """
        try:
            if date is None:
                df = self.collect()
            else:
                df = self.collect(date)

            if df is None or df.empty or 'entrust_type' not in df.columns:
                return {'error': '无法获取机构活动数据'}

            # 统计机构活动
            institution_types = ['机构专用', '机构', 'QFII', '社保', '保险', '基金']

            institution_stats = {}
            total_amount = df['net_buy_amount_yuan'].sum() if 'net_buy_amount_yuan' in df.columns else 0

            inst_type_count = {}
            for inst_type in institution_types:
                mask = df['entrust_type_name'] == inst_type
                inst_count = len(df[mask])
                if inst_count > 0:
                    inst_amount = df.loc[mask, 'net_buy_amount_yuan'].sum()
                    inst_type_count[inst_type] = {
                        'count': inst_count,
                        'amount': inst_amount,
                        'ratio': inst_amount / total_amount if total_amount > 0 else 0
                    }

            summary = {
                'date': date or datetime.now().strftime('%Y-%m-%d'),
                'total_amount': total_amount,
                'institution_count': sum(count['count'] for count in inst_type_count.values()),
                'institution_ratio': sum(count['ratio'] for count in inst_type_count.values()),
                'institution_details': inst_type_count,
                'top_institutions': df.nlargest(5, 'buy_amount')[['entrust_name', 'buy_amount']].to_dict('records') if 'entrust_name' in df.columns else []
            }

            return summary

        except Exception as e:
            logger.error(f"获取机构活动失败: {e}")
            return {'error': str(e)}

    def get_board_summary(self, date: str = None) -> Dict[str, Any]:
        """
        获取板块龙虎榜摘要

        Args:
            date: 日期，默认为最新

        Returns:
            Dict: 板块摘要
        """
        try:
            if date is None:
                df = self.collect()
            else:
                df = self.collect(date)

            if df is None or df.empty or 'board_name' not in df.columns:
                return {'error': '无法获取板块数据'}

            # 按板块统计
            board_stats = df.groupby('board_name').agg({
                'code': 'count',
                'net_buy_amount': 'sum',
                'net_buy_amount_yuan': 'sum'
            }).rename(columns={
                'code': 'stock_count',
                'net_buy_amount': 'net_buy_amount_wan',
                'net_buy_amount_yuan': 'net_buy_amount_yuan'
            }).reset_index()

            # 排序
            board_stats = board_stats.sort_values('net_buy_amount_yuan', ascending=False)

            summary = {
                'date': date or datetime.now().strftime('%Y-%m-%d'),
                'total_boards': len(board_stats),
                'total_amount': board_stats['net_buy_amount_yuan'].sum(),
                'top_boards': board_stats.head(5).to_dict('records'),
                'board_stats': board_stats.to_dict('records')
            }

            return summary

        except Exception as e:
            logger.error(f"获取板块摘要失败: {e}")
            return {'error': str(e)}

    def get_limit_up_stocks(self, date: str = None) -> pd.DataFrame:
        """
        获取涨停板龙虎榜数据

        Args:
            date: 日期，默认为最新

        Returns:
            DataFrame: 涨停板龙虎榜数据
        """
        try:
            if date is None:
                df = self.collect()
            else:
                df = self.collect(date)

            if df is None or df.empty:
                return pd.DataFrame()

            # 筛选涨停板
            limit_stocks = df[df['limit_up'] == 1].copy()

            if not limit_stocks.empty:
                logger.info(f"找到 {len(limit_stocks)} 只涨停板龙虎榜股票")
                return limit_stocks
            else:
                logger.info("没有涨停板龙虎榜股票")
                return pd.DataFrame()

        except Exception as e:
            logger.error(f"获取涨停板龙虎榜失败: {e}")
            return pd.DataFrame()

    def _collect_data(self, **kwargs) -> Optional[pd.DataFrame]:
        """
        实际的数据采集逻辑

        Args:
            **kwargs: 采集参数

        Returns:
            DataFrame: 采集的数据
        """
        trade_date = kwargs.get('trade_date')
        min_net_buy = kwargs.get('min_net_buy')

        return self._collect_from_eastmoney(trade_date, min_net_buy)