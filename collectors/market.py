"""
市场行情数据采集器 - IMPLEMENTATION_PLAN.md
采集全市场股票行情数据，支持mootdx和腾讯财经两个数据源
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
import time
import logging

from .base import BaseCollector
from core.config import config

logger = logging.getLogger(__name__)

try:
    import mootdx
    MOOTDX_AVAILABLE = True
except ImportError:
    MOOTDX_AVAILABLE = False
    logger.warning("mootdx 不可用，将使用腾讯财经作为备用数据源")

try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False
    logger.warning("requests 不可用")

class MarketCollector(BaseCollector):
    """市场行情数据采集器"""

    def __init__(self):
        super().__init__('market')
        self.tdx_client = None
        self._init_tdx_client()

    def _init_tdx_client(self):
        """初始化mootdx客户端"""
        if MOOTDX_AVAILABLE:
            try:
                self.tdx_client = mootdx.Stock(
                    timeout=config.get('em_timeout', 15)
                )
                logger.info("mootdx 客户端初始化成功")
            except Exception as e:
                logger.error(f"mootdx 客户端初始化失败: {e}")
                self.tdx_client = None

    def collect(self, date: Optional[str] = None, no_tdx: bool = False) -> Optional[pd.DataFrame]:
        """
        采集市场行情数据

        Args:
            date: 日期，格式为 YYYY-MM-DD，默认为当前日期
            no_tdx: 是否禁用mootdx，使用腾讯财经备用数据源

        Returns:
            DataFrame: 市场行情数据
        """
        if not self.should_collect('market'):
            return None

        if no_tdx:
            logger.info("使用腾讯财经数据源")
            return self._collect_from_tencent(date)
        elif self.tdx_client is not None:
            logger.info("使用 mootdx 数据源")
            return self._collect_from_tdx(date)
        else:
            logger.warning("mootdx 不可用，自动切换到腾讯财经")
            return self._collect_from_tencent(date)

    def _collect_from_tdx(self, date: Optional[str] = None) -> Optional[pd.DataFrame]:
        """
        从mootdx采集数据

        Args:
            date: 日期

        Returns:
            DataFrame: 市场行情数据
        """
        try:
            if date:
                # 获取指定日期的数据
                df = self.tdx_client.daily(date=date)
            else:
                # 获取最新数据
                df = self.tdx_client.daily()

            if df is not None and not df.empty:
                # 数据预处理
                df = self._preprocess_tdx_data(df)
                return df
            else:
                logger.warning("mootdx 返回空数据")
                return None

        except Exception as e:
            logger.error(f"从 mootdx 采集失败: {e}")
            # 尝试备用数据源
            return self._collect_from_tencent(date)

    def _collect_from_tencent(self, date: Optional[str] = None) -> Optional[pd.DataFrame]:
        """
        从腾讯财经采集数据

        Args:
            date: 日期

        Returns:
            DataFrame: 市场行情数据
        """
        if not REQUESTS_AVAILABLE:
            logger.error("requests 不可用，无法从腾讯财经采集数据")
            return None

        try:
            if date:
                # 格式化日期
                date_str = date.replace('-', '')
            else:
                # 获取最新交易日期
                date_str = datetime.now().strftime('%Y%m%d')

            # 腾讯财经API
            url = "https://qt.gtimg.cn/q="
            # 获取所有股票列表
            stock_list_url = f"{url}1"
            response = requests.get(stock_list_url, timeout=10)
            response.encoding = 'gbk'

            if response.status_code != 200:
                logger.error(f"腾讯财经请求失败: {response.status_code}")
                return None

            # 解析股票列表
            stocks = self._parse_tencent_stocks(response.text)
            if not stocks:
                logger.error("解析股票列表失败")
                return None

            # 批量获取行情数据
            df = self._batch_get_tencent_quotes(stocks, date_str)

            if df is not None and not df.empty:
                # 数据预处理
                df = self._preprocess_tencent_data(df)
                return df
            else:
                logger.warning("腾讯财经返回空数据")
                return None

        except Exception as e:
            logger.error(f"从腾讯财经采集失败: {e}")
            return None

    def _parse_tencent_stocks(self, response_text: str) -> List[Dict]:
        """
        解析腾讯财经返回的股票列表

        Args:
            response_text: 响应文本

        Returns:
            List[Dict]: 股票列表
        """
        stocks = []
        lines = response_text.split('\n')

        for line in lines:
            if line.strip() and line.startswith('v_hq_str_'):
                try:
                    # 解析格式: v_hq_str_sh600519="1~贵州茅台~1680.00~..."
                    parts = line.split('=')
                    if len(parts) == 2:
                        stock_info = parts[1].strip('"').split('~')
                        if len(stock_info) >= 3:
                            code = parts[0].split('_')[-1]
                            market = 'SH' if code.startswith('6') else 'SZ'
                            full_code = f"{market}{code}"

                            stocks.append({
                                'code': full_code,
                                'name': stock_info[0],
                                'symbol': f"{market}.{code}"
                            })
                except Exception as e:
                    logger.warning(f"解析股票信息失败: {line}, 错误: {e}")

        return stocks

    def _batch_get_tencent_quotes(self, stocks: List[Dict], date: str) -> Optional[pd.DataFrame]:
        """
        批量获取腾讯财经行情数据

        Args:
            stocks: 股票列表
            date: 日期

        Returns:
            DataFrame: 行情数据
        """
        try:
            # 分批获取，避免请求过大
            batch_size = 100
            all_data = []

            for i in range(0, len(stocks), batch_size):
                batch = stocks[i:i + batch_size]
                symbols = [s['symbol'] for s in batch]

                # 构建请求URL
                url = f"https://qt.gtimg.cn/q={''.join(symbols)}"

                response = requests.get(url, timeout=30)
                response.encoding = 'gbk'

                if response.status_code == 200:
                    batch_data = self._parse_tencent_quotes_batch(response.text, batch)
                    all_data.extend(batch_data)
                else:
                    logger.error(f"批量请求失败: {response.status_code}")

                # 添加延迟，避免请求过快
                time.sleep(0.1)

            if all_data:
                return pd.DataFrame(all_data)
            else:
                return None

        except Exception as e:
            logger.error(f"批量获取行情数据失败: {e}")
            return None

    def _parse_tencent_quotes_batch(self, response_text: str, batch_stocks: List[Dict]) -> List[Dict]:
        """
        解析批量行情数据

        Args:
            response_text: 响应文本
            batch_stocks: 当批次的股票列表

        Returns:
            List[Dict]: 解析后的数据
        """
        batch_data = []
        stock_map = {s['symbol']: s for s in batch_stocks}

        for line in response_text.split('\n'):
            if line.strip() and line.startswith('~'):
                try:
                    # 解析格式: ~sh600519~贵州茅台~1680.00~...
                    parts = line.split('~')
                    if len(parts) >= 8:
                        symbol = parts[1]
                        stock_info = stock_map.get(symbol)
                        if stock_info:
                            data = {
                                'code': stock_info['code'],
                                'name': parts[2],
                                'price': float(parts[3]) if parts[3] else 0,
                                'change_pct': float(parts[4]) if parts[4] else 0,
                                'change': float(parts[5]) if parts[5] else 0,
                                'volume': float(parts[8]) if parts[8] else 0,
                                'amount': float(parts[9]) if parts[9] else 0,
                                'turnover_rate': float(parts[10]) if parts[10] else 0,
                                'pe_ratio': float(parts[39]) if parts[39] else 0,
                                'market_cap': float(parts[45]) if parts[45] else 0
                            }
                            batch_data.append(data)
                except Exception as e:
                    logger.warning(f"解析批量行情数据失败: {line}, 错误: {e}")

        return batch_data

    def _preprocess_tdx_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        预处理mootdx数据

        Args:
            df: 原始数据

        Returns:
            DataFrame: 处理后的数据
        """
        # 重命名列
        column_mapping = {
            'code': 'code',
            'name': 'name',
            'date': 'date',
            'open': 'open',
            'high': 'high',
            'low': 'low',
            'close': 'price',
            'volume': 'volume',
            'amount': 'amount',
            'change': 'change',
            'change_pct': 'change_pct'
        }

        # 只保留需要的列
        available_columns = {k: v for k, v in column_mapping.items() if k in df.columns}
        df = df[list(available_columns.keys())].rename(columns=available_columns)

        # 数据清洗
        if 'price' in df.columns:
            df['price'] = pd.to_numeric(df['price'], errors='coerce')
        if 'change_pct' in df.columns:
            df['change_pct'] = pd.to_numeric(df['change_pct'], errors='coerce')
        if 'volume' in df.columns:
            df['volume'] = pd.to_numeric(df['volume'], errors='coerce')
        if 'amount' in df.columns:
            df['amount'] = pd.to_numeric(df['amount'], errors='coerce')

        # 去重
        if 'date' in df.columns:
            df = df.drop_duplicates(subset=['code', 'date'])
        else:
            df = df.drop_duplicates(subset=['code'])

        # 添加计算字段
        df['turnover_rate'] = (df['amount'] / (df['price'] * df['volume'])) * 100 if 'amount' in df.columns and 'volume' in df.columns else 0

        return df

    def _preprocess_tencent_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        预处理腾讯财经数据

        Args:
            df: 原始数据

        Returns:
            DataFrame: 处理后的数据
        """
        # 确保数据类型正确
        numeric_columns = ['price', 'change_pct', 'change', 'volume', 'amount', 'turnover_rate', 'pe_ratio', 'market_cap']
        for col in numeric_columns:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')

        # 数据清洗
        df = df.dropna(subset=['code', 'name', 'price'])

        # 去重
        df = df.drop_duplicates(subset=['code'])

        # 添加交易日期（如果不存在）
        if 'date' not in df.columns:
            df['date'] = datetime.now().strftime('%Y-%m-%d')

        # 确保涨跌幅格式正确
        if 'change_pct' in df.columns:
            # 腾讯财经返回的是字符串，如 '+5.58' 或 '-3.21'
            df['change_pct'] = df['change_pct'].str.replace('+', '').astype(float)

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
        no_tdx = kwargs.get('no_tdx', False)

        if no_tdx:
            return self._collect_from_tencent(date)
        else:
            return self._collect_from_tdx(date)

    def get_market_summary(self) -> Dict[str, Any]:
        """
        获取市场摘要信息

        Returns:
            Dict: 市场摘要
        """
        try:
            # 获取最新数据
            df = self.collect()
            if df is None or df.empty:
                return {'error': '无法获取市场数据'}

            # 计算摘要信息
            summary = {
                'total_stocks': len(df),
                'up_count': len(df[df['change_pct'] > 0]),
                'down_count': len(df[df['change_pct'] < 0]),
                'flat_count': len(df[df['change_pct'] == 0]),
                'avg_change_pct': df['change_pct'].mean(),
                'total_amount': df['amount'].sum(),
                'avg_price': df['price'].mean(),
                'max_price': df['price'].max(),
                'min_price': df['price'].min(),
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }

            return summary

        except Exception as e:
            logger.error(f"获取市场摘要失败: {e}")
            return {'error': str(e)}

    def get_top_movers(self, n: int = 10, direction: str = 'up') -> pd.DataFrame:
        """
        获取涨跌幅排行榜

        Args:
            n: 返回数量
            direction: 'up' 或 'down'

        Returns:
            DataFrame: 排行榜数据
        """
        try:
            df = self.collect()
            if df is None or df.empty:
                return pd.DataFrame()

            if direction == 'up':
                return df.nlargest(n, 'change_pct')
            else:
                return df.nsmallest(n, 'change_pct')

        except Exception as e:
            logger.error(f"获取涨跌幅排行榜失败: {e}")
            return pd.DataFrame()