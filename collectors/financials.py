"""
财报数据采集器 - IMPLEMENTATION_PLAN.md
采集上市公司季度财报数据
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
import time
import logging

from collectors.base import BaseCollector
from core.config import config

logger = logging.getLogger(__name__)

try:
    import mootdx
    MOOTDX_AVAILABLE = True
except ImportError:
    MOOTDX_AVAILABLE = False
    logger.warning("mootdx 不可用")

class FinancialsCollector(BaseCollector):
    """财报数据采集器"""

    def __init__(self):
        super().__init__('financials')
        self.tdx_client = None
        self._init_tdx_client()

    def _init_tdx_client(self):
        """初始化mootdx客户端"""
        if MOOTDX_AVAILABLE:
            try:
                self.tdx_client = mootdx.Finance(
                    timeout=config.get('em_timeout', 15)
                )
                logger.info("mootdx 财务客户端初始化成功")
            except Exception as e:
                logger.error(f"mootdx 财务客户端初始化失败: {e}")
                self.tdx_client = None

    def collect(self, report_date: Optional[str] = None, codes: Optional[List[str]] = None) -> Optional[pd.DataFrame]:
        """
        采集财报数据

        Args:
            report_date: 报告日期，格式为 YYYY-MM-DD 或 YYYYMMDD
            codes: 指定股票代码列表

        Returns:
            DataFrame: 财报数据
        """
        if not self.should_collect('financials'):
            return None

        if self.tdx_client:
            return self._collect_from_tdx(report_date, codes)
        else:
            logger.error("mootdx 不可用，无法采集财报数据")
            return None

    def _collect_from_tdx(self, report_date: Optional[str] = None, codes: Optional[List[str]] = None) -> Optional[pd.DataFrame]:
        """
        从mootdx采集财报数据

        Args:
            report_date: 报告日期
            codes: 股票代码列表

        Returns:
            DataFrame: 财报数据
        """
        try:
            # 处理报告日期
            if report_date:
                # 转换为YYYYMMDD格式
                if '-' in report_date:
                    report_date = report_date.replace('-', '')
            else:
                # 获取最新报告期
                report_date = datetime.now().strftime('%Y%m%d')

            logger.info(f"开始采集财报数据，报告日期: {report_date}")

            all_data = []

            # 获取财报数据
            if codes:
                # 指定股票代码
                for code in codes:
                    try:
                        df = self.tdx_client.finance(
                            symbol=code,
                            report_date=report_date
                        )
                        if df is not None and not df.empty:
                            df['code'] = code
                            all_data.append(df)
                    except Exception as e:
                        logger.warning(f"获取股票 {code} 财报失败: {e}")
            else:
                # 获取所有股票财报
                df = self.tdx_client.finance(report_date=report_date)
                if df is not None and not df.empty:
                    all_data.append(df)

            if all_data:
                # 合并数据
                result = pd.concat(all_data, ignore_index=True)
                # 数据预处理
                result = self._preprocess_financials_data(result, report_date)
                logger.info(f"采集财报数据成功: {len(result)} 条记录")
                return result
            else:
                logger.warning("mootdx 返回空数据")
                return None

        except Exception as e:
            logger.error(f"从 mootdx 采集财报失败: {e}")
            return None

    def _preprocess_financials_data(self, df: pd.DataFrame, report_date: str) -> pd.DataFrame:
        """
        预处理财报数据

        Args:
            df: 原始数据
            report_date: 报告日期

        Returns:
            DataFrame: 处理后的数据
        """
        # 重命名列
        column_mapping = {
            'SECUCODE': 'code',               # 证券代码
            'SECURITYNAME_ABBR': 'name',     # 证券简称
            'REPORTDATE': 'report_date',      # 报告日期
            'TOTALASSETS': 'total_assets',    # 总资产
            'TOTALLIABILITIES': 'total_liabilities',  # 总负债
            'TOTALOWNERSEQUITY': 'equity',    # 股东权益
            'OPERATEREVENUE': 'revenue',      # 营业收入
            'OPERATECOST': 'operating_cost',  # 营业成本
            'TOTALPROFIT': 'total_profit',    # 利润总额
            'NETPROFIT': 'net_profit',        # 净利润
            'EPS': 'eps',                     # 每股收益
            'ROE': 'roe',                     # 净资产收益率
            'OPERATECASHFLOWPS': 'ocf_per_share',  # 每股经营现金流
            'FREECASHFLOWPS': 'fcf_per_share'     # 每股自由现金流
        }

        # 重命名列
        df = df.rename(columns={k: v for k, v in column_mapping.items() if k in df.columns})

        # 数据类型转换
        numeric_fields = ['total_assets', 'total_liabilities', 'equity',
                         'revenue', 'operating_cost', 'total_profit', 'net_profit',
                         'eps', 'roe', 'ocf_per_share', 'fcf_per_share']

        for field in numeric_fields:
            if field in df.columns:
                df[field] = pd.to_numeric(df[field], errors='coerce')

        # 处理报告日期
        if 'report_date' in df.columns:
            # 确保报告日期格式统一
            df['report_date'] = pd.to_datetime(df['report_date'], errors='coerce').dt.strftime('%Y-%m-%d')
        else:
            df['report_date'] = report_date

        # 添加计算字段
        # 1. 净利率 = 净利润 / 营业收入
        if 'net_profit' in df.columns and 'revenue' in df.columns:
            df['net_profit_margin'] = (df['net_profit'] / df['revenue']) * 100

        # 2. 资产负债率 = 总负债 / 总资产
        if 'total_liabilities' in df.columns and 'total_assets' in df.columns:
            df['debt_ratio'] = (df['total_liabilities'] / df['total_assets']) * 100

        # 3. 每股净资产 = 股东权益 / 总股本
        if 'equity' in df.columns:
            # 假设总股本可以通过流通股本估算
            # 这里使用简化计算
            df['bps'] = df['equity'] / 100000000  # 假设1亿股

        # 4. 经营活动现金流净额
        if 'ocf_per_share' in df.columns:
            # 每股经营现金流转换为总现金流
            # 假设总股本为1亿股
            df['ocf_total'] = df['ocf_per_share'] * 100000000

        # 数据清洗
        if 'code' in df.columns:
            # 确保股票代码格式正确
            df['code'] = df['code'].astype(str).str.zfill(6)

            # 去除无效数据
            df = df.dropna(subset=['code', 'name'])

        # 去重
        if 'code' in df.columns and 'report_date' in df.columns:
            df = df.drop_duplicates(subset=['code', 'report_date'])

        # 添加数据更新时间
        df['update_time'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        return df

    def collect_latest(self, codes: Optional[List[str]] = None) -> Optional[pd.DataFrame]:
        """
        采集最新财报数据

        Args:
            codes: 指定股票代码列表

        Returns:
            DataFrame: 最新财报数据
        """
        # 获取最新报告期
        current_date = datetime.now()

        # Q1: 4月30日前，Q2: 8月31日前，Q3: 10月31日前，Q4: 次年4月30日前
        if current_date.month < 4:
            report_date = (current_date.replace(year=current_date.year-1, month=12, day=31)).strftime('%Y%m%d')
        elif current_date.month < 8:
            report_date = (current_date.replace(month=3, day=31)).strftime('%Y%m%d')
        elif current_date.month < 10:
            report_date = (current_date.replace(month=6, day=30)).strftime('%Y%m%d')
        elif current_date.month < 12:
            report_date = (current_date.replace(month=9, day=30)).strftime('%Y%m%d')
        else:
            report_date = (current_date.replace(year=current_date.year+1, month=3, day=31)).strftime('%Y%m%d')

        logger.info(f"最新财报报告期: {report_date}")
        return self.collect(report_date, codes)

    def collect_by_codes(self, codes: List[str], report_date: Optional[str] = None) -> pd.DataFrame:
        """
        按股票代码采集财报数据

        Args:
            codes: 股票代码列表
            report_date: 报告日期

        Returns:
            DataFrame: 财报数据
        """
        try:
            if not codes:
                return pd.DataFrame()

            logger.info(f"开始采集 {len(codes)} 只股票的财报数据")

            all_data = []

            # 分批处理，避免请求过大
            batch_size = 100
            for i in range(0, len(codes), batch_size):
                batch_codes = codes[i:i + batch_size]
                logger.info(f"处理批次 {i//batch_size + 1}: {len(batch_codes)} 只股票")

                batch_data = self.collect(report_date, batch_codes)
                if batch_data is not None and not batch_data.empty:
                    all_data.append(batch_data)

                # 添加延迟，避免请求过快
                time.sleep(0.5)

            if all_data:
                result = pd.concat(all_data, ignore_index=True)
                logger.info(f"财报数据采集完成: {len(result)} 条记录")
                return result
            else:
                logger.warning("没有采集到财报数据")
                return pd.DataFrame()

        except Exception as e:
            logger.error(f"按代码采集财报失败: {e}")
            return pd.DataFrame()

    def get_financial_indicators(self, code: str) -> pd.DataFrame:
        """
        获取特定股票的财务指标

        Args:
            code: 股票代码

        Returns:
            DataFrame: 财务指标
        """
        try:
            df = self.collect_latest([code])
            if df is None or df.empty:
                return pd.DataFrame()

            # 返回关键财务指标
            indicators = [
                'revenue', 'net_profit', 'eps', 'roe',
                'total_assets', 'total_liabilities', 'equity'
            ]

            available_indicators = [col for col in indicators if col in df.columns]
            result = df[df['code'] == code][['code', 'name', 'report_date'] + available_indicators]

            return result

        except Exception as e:
            logger.error(f"获取财务指标失败: {e}")
            return pd.DataFrame()

    def find_stocks_by_roe(self, min_roe: float = 10, max_roe: float = 30) -> pd.DataFrame:
        """
        查找特定ROE区间的股票

        Args:
            min_roe: 最小ROE
            max_roe: 最大ROE

        Returns:
            DataFrame: 符合条件的股票
        """
        try:
            df = self.collect_latest()
            if df is None or df.empty or 'roe' not in df.columns:
                return pd.DataFrame()

            # 筛选ROE在区间的股票
            result = df[
                (df['roe'] >= min_roe) &
                (df['roe'] <= max_roe) &
                df['roe'].notna()
            ].sort_values('roe', ascending=False)

            logger.info(f"找到 {len(result)} 只ROE在 {min_roe}-{max_roe}% 之间的股票")
            return result

        except Exception as e:
            logger.error(f"按ROE筛选股票失败: {e}")
            return pd.DataFrame()

    def find_stocks_by_growth(self, min_growth: float = 20) -> pd.DataFrame:
        """
        查找高增长股票

        Args:
            min_growth: 最小增长率（营收或净利润）

        Returns:
            DataFrame: 高增长股票
        """
        try:
            df = self.collect_latest()
            if df is None or df.empty:
                return pd.DataFrame()

            # 计算增长率（这里简化处理，实际应该同比）
            growth_stocks = pd.DataFrame()

            # 按营收增长筛选
            if 'revenue' in df.columns:
                revenue_growth = df[df['revenue'] > 0].copy()
                revenue_growth['revenue_growth'] = revenue_growth['revenue'] / revenue_growth['revenue'].shift(1) - 1
                revenue_stocks = revenue_growth[revenue_growth['revenue_growth'] * 100 >= min_growth]
                growth_stocks = pd.concat([growth_stocks, revenue_stocks])

            # 按净利润增长筛选
            if 'net_profit' in df.columns:
                profit_growth = df[df['net_profit'] > 0].copy()
                profit_growth['profit_growth'] = profit_growth['net_profit'] / profit_growth['net_profit'].shift(1) - 1
                profit_stocks = profit_growth[profit_growth['profit_growth'] * 100 >= min_growth]
                growth_stocks = pd.concat([growth_stocks, profit_stocks])

            # 去重并排序
            if not growth_stocks.empty:
                growth_stocks = growth_stocks.drop_duplicates(subset=['code'])
                growth_stocks = growth_stocks.sort_values('revenue_growth', ascending=False)
                logger.info(f"找到 {len(growth_stocks)} 只高增长股票")
                return growth_stocks.head(100)  # 返回前100只
            else:
                logger.info("没有找到高增长股票")
                return pd.DataFrame()

        except Exception as e:
            logger.error(f"查找高增长股票失败: {e}")
            return pd.DataFrame()

    def get_financial_summary(self) -> Dict[str, Any]:
        """
        获取财报数据摘要

        Returns:
            Dict: 摘要信息
        """
        try:
            df = self.collect_latest()
            if df is None or df.empty:
                return {'error': '无法获取财报数据'}

            # 计算摘要
            summary = {
                'total_stocks': len(df),
                'total_revenue': float(df['revenue'].sum()) if 'revenue' in df.columns else 0,
                'total_profit': float(df['net_profit'].sum()) if 'net_profit' in df.columns else 0,
                'avg_roe': float(df['roe'].mean()) if 'roe' in df.columns else 0,
                'avg_eps': float(df['eps'].mean()) if 'eps' in df.columns else 0,
                'high_roe_count': len(df[df['roe'] > 20]) if 'roe' in df.columns else 0,
                'high_growth_count': len(df[df['revenue'] > 1000000000]) if 'revenue' in df.columns else 0,
                'top_revenue': df.nlargest(5, 'revenue')[['name', 'revenue']].to_dict('records') if 'revenue' in df.columns else [],
                'top_roe': df.nlargest(5, 'roe')[['name', 'roe']].to_dict('records') if 'roe' in df.columns else []
            }

            return summary

        except Exception as e:
            logger.error(f"获取财报摘要失败: {e}")
            return {'error': str(e)}

    def _collect_data(self, **kwargs) -> Optional[pd.DataFrame]:
        """
        实际的数据采集逻辑

        Args:
            **kwargs: 采集参数

        Returns:
            DataFrame: 采集的数据
        """
        report_date = kwargs.get('report_date')
        codes = kwargs.get('codes')

        return self._collect_from_tdx(report_date, codes)