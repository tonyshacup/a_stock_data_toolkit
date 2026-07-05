"""
个股资金流数据采集器 - IMPLEMENTATION_PLAN.md
采集个股120日资金流向数据，包括主力、游资、散户等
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

class FundFlowCollector(BaseCollector):
    """个股资金流数据采集器"""

    def __init__(self):
        super().__init__('enhanced/fund_flow')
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

    def collect(self, codes: Optional[List[str]] = None, days: int = 120) -> Optional[pd.DataFrame]:
        """
        采集个股资金流数据

        Args:
            codes: 股票代码列表，None表示全部
            days: 统计天数

        Returns:
            DataFrame: 个股资金流数据
        """
        if not self.should_collect('enhanced'):
            return None

        if REQUESTS_AVAILABLE and self.em_session:
            return self._collect_from_eastmoney(codes, days)
        else:
            logger.error("东方财富API不可用，无法采集个股资金流数据")
            return None

    def _collect_from_eastmoney(self, codes: Optional[List[str]] = None, days: int = 120) -> Optional[pd.DataFrame]:
        """
        从东方财富API采集个股资金流数据

        Args:
            codes: 股票代码列表
            days: 统计天数

        Returns:
            DataFrame: 个股资金流数据
        """
        try:
            # 东方财富个股资金流API
            url = "https://datacenter-web.eastmoney.com/api/data/v1/get"

            # 构建参数
            params = {
                "sortColumns": "NETBUYAMT",
                "sortOrder": "desc",
                "pageSize": "500",
                "pageNumber": "1",
                "reportName": "RPT_DAILYBILLBOARD_HISDETAIL",
                "quoteColumns": "ALL",
                "filter": f"(PERIOD={days})"
            }

            # 添加股票代码过滤
            if codes:
                code_filter = " OR ".join([f"SECUCODE='{code}'" for code in codes])
                params["filter"] += f" AND ({code_filter})"

            # 发送请求
            response = self.em_session.get(url, params=params, timeout=15)
            response.encoding = 'utf-8'

            if response.status_code != 200:
                logger.error(f"东方财富API请求失败: {response.status_code}")
                return None

            # 解析JSON响应
            data = response.json()
            if data.get('result') is None or not data['result'].get('data'):
                logger.warning("东方财富API返回空数据")
                return None

            # 转换为DataFrame
            df = pd.DataFrame(data['result']['data'])

            # 数据预处理
            df = self._preprocess_fund_flow_data(df, days)

            return df

        except Exception as e:
            logger.error(f"从东方财富采集个股资金流失败: {e}")
            return None

    def _preprocess_fund_flow_data(self, df: pd.DataFrame, days: int) -> pd.DataFrame:
        """
        预处理个股资金流数据

        Args:
            df: 原始数据
            days: 统计天数

        Returns:
            DataFrame: 处理后的数据
        """
        # 重命名列
        column_mapping = {
            'SECUCODE': 'secucode',           # 证券代码
            'SECURITYNAME_ABBR': 'name',      # 证券简称
            'CLOSEPRICE': 'close_price',      # 收盘价
            'CHGRATE': 'change_pct',          # 涨跌幅
            'TURNOVER': 'turnover_rate',      # 换手率
            'MAINNETBUYAMT': 'main_net_buy',  # 主力净买入额
            'RETAILNETBUYAMT': 'retail_net_buy', # 散户净买入额
            'RETAILBUYAMT': 'retail_buy_amount', # 散户买入额
            'RETAILSELAMT': 'retail_sell_amount', # 散户卖出额
            'BOARDNAME': 'board_name',        # 所属板块
            'TRADEDATE': 'trade_date',        # 交易日期
            'MARKETCAP': 'market_cap',        # 总市值
            'ZDF': 'limit_up'                 # 涨停
        }

        # 重命名列
        df = df.rename(columns={k: v for k, v in column_mapping.items() if k in df.columns})

        # 提取股票代码
        if 'secucode' in df.columns:
            df['code'] = df['secucode'].str.extract(r'(\d{6})')[0]

        # 数据类型转换
        numeric_fields = ['close_price', 'change_pct', 'turnover_rate',
                         'main_net_buy', 'retail_net_buy',
                         'retail_buy_amount', 'retail_sell_amount',
                         'market_cap', 'limit_up']

        for field in numeric_fields:
            if field in df.columns:
                df[field] = pd.to_numeric(df[field], errors='coerce')

        # 添加统计天数
        df['period_days'] = days

        # 标准化数据
        if 'main_net_buy' in df.columns:
            # 主力净买入额单位转换为亿元
            df['main_net_buy_yuan'] = df['main_net_buy']
            df['main_net_buy'] = df['main_net_buy'] / 100000000

        if 'retail_net_buy' in df.columns:
            # 散户净买入额单位转换为亿元
            df['retail_net_buy_yuan'] = df['retail_net_buy']
            df['retail_net_buy'] = df['retail_net_buy'] / 100000000

        if 'retail_buy_amount' in df.columns:
            # 散户买入额单位转换为亿元
            df['retail_buy_amount_yuan'] = df['retail_buy_amount']
            df['retail_buy_amount'] = df['retail_buy_amount'] / 100000000

        if 'retail_sell_amount' in df.columns:
            # 散户卖出额单位转换为亿元
            df['retail_sell_amount_yuan'] = df['retail_sell_amount']
            df['retail_sell_amount'] = df['retail_sell_amount'] / 100000000

        if 'market_cap' in df.columns:
            # 市值单位转换为亿元
            df['market_cap_yuan'] = df['market_cap']
            df['market_cap'] = df['market_cap'] / 100000000

        # 计算主力净买入占比
        if 'main_net_buy' in df.columns and 'retail_net_buy' in df.columns:
            df['main_ratio'] = (df['main_net_buy'] / (df['main_net_buy'] + df['retail_net_buy'])).fillna(0)

        # 计算散户净买入占比
        if 'retail_net_buy' in df.columns and 'main_net_buy' in df.columns:
            df['retail_ratio'] = (df['retail_net_buy'] / (df['main_net_buy'] + df['retail_net_buy'])).fillna(0)

        # 数据清洗
        if 'code' in df.columns:
            # 确保股票代码格式正确
            df['code'] = df['code'].str.zfill(6)

            # 去除无效数据
            df = df.dropna(subset=['code', 'name'])

        # 去重
        if 'code' in df.columns:
            df = df.drop_duplicates(subset=['code'])

        return df

    def collect_by_codes(self, codes: List[str], days: int = 120) -> pd.DataFrame:
        """
        按股票代码采集资金流数据

        Args:
            codes: 股票代码列表
            days: 统计天数

        Returns:
            DataFrame: 资金流数据
        """
        try:
            if not codes:
                return pd.DataFrame()

            logger.info(f"开始采集 {len(codes)} 只股票的资金流数据")

            all_data = []

            # 分批处理，避免请求过大
            batch_size = 100
            for i in range(0, len(codes), batch_size):
                batch_codes = codes[i:i + batch_size]
                logger.info(f"处理批次 {i//batch_size + 1}: {len(batch_codes)} 只股票")

                batch_data = self.collect(batch_codes, days)
                if batch_data is not None and not batch_data.empty:
                    all_data.append(batch_data)

                # 添加延迟，避免请求过快
                time.sleep(0.5)

            if all_data:
                result = pd.concat(all_data, ignore_index=True)
                logger.info(f"资金流数据采集完成: {len(result)} 条记录")
                return result
            else:
                logger.warning("没有采集到资金流数据")
                return pd.DataFrame()

        except Exception as e:
            logger.error(f"按代码采集资金流失败: {e}")
            return pd.DataFrame()

    def get_main_force_stocks(self, n: int = 10, direction: str = 'buy') -> pd.DataFrame:
        """
        获取主力动向股票

        Args:
            n: 返回数量
            direction: 'buy' 或 'sell'

        Returns:
            DataFrame: 主力动向股票
        """
        try:
            df = self.collect()

            if df is None or df.empty or 'main_net_buy' not in df.columns:
                return pd.DataFrame()

            if direction == 'buy':
                # 主力净买入
                result = df.nlargest(n, 'main_net_buy')
                logger.info(f"获取主力净买入TOP{n}: {len(result)} 只股票")
            else:
                # 主力净卖出
                result = df.nsmallest(n, 'main_net_buy')
                logger.info(f"获取主力净卖出TOP{n}: {len(result)} 只股票")

            return result

        except Exception as e:
            logger.error(f"获取主力动向股票失败: {e}")
            return pd.DataFrame()

    def get_retail_activity(self, n: int = 10) -> pd.DataFrame:
        """
        获取散户活跃股票

        Args:
            n: 返回数量

        Returns:
            DataFrame: 散户活跃股票
        """
        try:
            df = self.collect()

            if df is None or df.empty or 'retail_buy_amount' not in df.columns:
                return pd.DataFrame()

            # 按散户买入额排序
            result = df.nlargest(n, 'retail_buy_amount')
            logger.info(f"获取散户买入活跃TOP{n}: {len(result)} 只股票")

            return result

        except Exception as e:
            logger.error(f"获取散户活跃股票失败: {e}")
            return pd.DataFrame()

    def get_fund_flow_summary(self, days: int = 120) -> Dict[str, Any]:
        """
        获取资金流向摘要

        Args:
            days: 统计天数

        Returns:
            Dict: 资金流向摘要
        """
        try:
            df = self.collect(days=days)

            if df is None or df.empty:
                return {'error': '无法获取资金流向数据'}

            summary = {
                'period_days': days,
                'total_stocks': len(df),
                'main_total_net_buy': df['main_net_buy_yuan'].sum() if 'main_net_buy_yuan' in df.columns else 0,
                'retail_total_net_buy': df['retail_net_buy_yuan'].sum() if 'retail_net_buy_yuan' in df.columns else 0,
                'main_buy_count': len(df[df['main_net_buy'] > 0]) if 'main_net_buy' in df.columns else 0,
                'main_sell_count': len(df[df['main_net_buy'] < 0]) if 'main_net_buy' in df.columns else 0,
                'retail_buy_count': len(df[df['retail_net_buy'] > 0]) if 'retail_net_buy' in df.columns else 0,
                'retail_sell_count': len(df[df['retail_net_buy'] < 0]) if 'retail_net_buy' in df.columns else 0,
                'avg_main_ratio': df['main_ratio'].mean() if 'main_ratio' in df.columns else 0,
                'avg_retail_ratio': df['retail_ratio'].mean() if 'retail_ratio' in df.columns else 0,
                'top_main_buy': df.nlargest(5, 'main_net_buy')[['name', 'main_net_buy']].to_dict('records') if 'main_net_buy' in df.columns else [],
                'top_main_sell': df.nsmallest(5, 'main_net_buy')[['name', 'main_net_buy']].to_dict('records') if 'main_net_buy' in df.columns else []
            }

            return summary

        except Exception as e:
            logger.error(f"获取资金流向摘要失败: {e}")
            return {'error': str(e)}

    def get_board_fund_flow(self, board_name: str, days: int = 120) -> pd.DataFrame:
        """
        获取板块资金流

        Args:
            board_name: 板块名称
            days: 统计天数

        Returns:
            DataFrame: 板块资金流
        """
        try:
            df = self.collect(days=days)

            if df is None or df.empty or 'board_name' not in df.columns:
                return pd.DataFrame()

            # 筛选板块
            board_df = df[df['board_name'] == board_name]

            if not board_df.empty:
                logger.info(f"获取 {board_name} 板块资金流: {len(board_df)} 只股票")
                return board_df
            else:
                logger.warning(f"没有找到 {board_name} 板块的数据")
                return pd.DataFrame()

        except Exception as e:
            logger.error(f"获取板块资金流失败: {e}")
            return pd.DataFrame()

    def get_concentration_analysis(self, n: int = 20) -> pd.DataFrame:
        """
        获取资金集中度分析

        Args:
            n: 分析股票数量

        Returns:
            DataFrame: 资金集中度分析
        """
        try:
            df = self.collect()

            if df is None or df.empty or 'main_net_buy' not in df.columns:
                return pd.DataFrame()

            # 计算资金集中度
            df['main_net_buy_abs'] = df['main_net_buy_yuan'].abs()

            # 按主力净买入额排序
            top_stocks = df.nlargest(n, 'main_net_buy_abs')

            # 计算集中度指标
            total_main_buy = top_stocks['main_net_buy_abs'].sum()
            top_stocks['concentration_ratio'] = top_stocks['main_net_buy_abs'] / total_main_buy

            logger.info(f"获取资金集中度分析: {len(top_stocks)} 只股票")

            return top_stocks

        except Exception as e:
            logger.error(f"获取资金集中度分析失败: {e}")
            return pd.DataFrame()

    def get_force_comparison(self, code: str) -> Dict[str, Any]:
        """
        获取特定股票的主力与散户对比

        Args:
            code: 股票代码

        Returns:
            Dict: 主力与散户对比
        """
        try:
            df = self.collect([code])

            if df is None or df.empty or len(df) == 0:
                return {'error': '无法获取股票数据'}

            stock_data = df.iloc[0]

            comparison = {
                'code': stock_data.get('code', ''),
                'name': stock_data.get('name', ''),
                'main_net_buy': stock_data.get('main_net_buy', 0),
                'main_net_buy_yuan': stock_data.get('main_net_buy_yuan', 0),
                'retail_net_buy': stock_data.get('retail_net_buy', 0),
                'retail_net_buy_yuan': stock_data.get('retail_net_buy_yuan', 0),
                'main_ratio': stock_data.get('main_ratio', 0),
                'retail_ratio': stock_data.get('retail_ratio', 0),
                'close_price': stock_data.get('close_price', 0),
                'change_pct': stock_data.get('change_pct', 0),
                'turnover_rate': stock_data.get('turnover_rate', 0)
            }

            return comparison

        except Exception as e:
            logger.error(f"获取主力散户对比失败: {e}")
            return {'error': str(e)}

    def _collect_data(self, **kwargs) -> Optional[pd.DataFrame]:
        """
        实际的数据采集逻辑

        Args:
            **kwargs: 采集参数

        Returns:
            DataFrame: 采集的数据
        """
        codes = kwargs.get('codes')
        days = kwargs.get('days', 120)

        return self._collect_from_eastmoney(codes, days)