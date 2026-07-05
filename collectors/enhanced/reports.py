"""
研报数据采集器 - IMPLEMENTATION_PLAN.md
采集券商研报数据，包括评级、目标价、分析师等信息
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
import time
import json
import logging
import re

from collectors.base import BaseCollector
from core.config import config

logger = logging.getLogger(__name__)

try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False
    logger.warning("requests 不可用")

class ReportCollector(BaseCollector):
    """研报数据采集器"""

    def __init__(self):
        super().__init__('enhanced/reports')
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

    def collect(self, date: Optional[str] = None, broker: Optional[str] = None) -> Optional[pd.DataFrame]:
        """
        采集研报数据

        Args:
            date: 日期，格式为 YYYY-MM-DD
            broker: 券商名称，None表示全部

        Returns:
            DataFrame: 研报数据
        """
        if not self.should_collect('enhanced'):
            return None

        if REQUESTS_AVAILABLE and self.em_session:
            return self._collect_from_eastmoney(date, broker)
        else:
            logger.error("东方财富API不可用，无法采集研报数据")
            return None

    def _collect_from_eastmoney(self, date: Optional[str] = None, broker: Optional[str] = None) -> Optional[pd.DataFrame]:
        """
        从东方财富API采集研报数据

        Args:
            date: 日期
            broker: 券商名称

        Returns:
            DataFrame: 研报数据
        """
        try:
            # 获取今日数据
            if date is None:
                date = datetime.now().strftime('%Y-%m-%d')

            # 东方财富研报API
            url = "https://datacenter-web.eastmoney.com/api/data/v1/get"

            # 构建参数
            params = {
                "sortColumns": "PUBLISHDATE",
                "sortOrder": "desc",
                "pageSize": "500",
                "pageNumber": "1",
                "reportName": "RPT_BROKERAGE_RESEARCH",
                "quoteColumns": "ALL",
                "filter": f"(PUBLISHDATE>='{date} 00:00:00' AND PUBLISHDATE<='{date} 23:59:59')"
            }

            # 添加券商过滤
            if broker:
                params["filter"] += f" AND (BROKERNAME='{broker}')"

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
            df = self._preprocess_report_data(df, date)

            return df

        except Exception as e:
            logger.error(f"从东方财富采集研报失败: {e}")
            return None

    def _preprocess_report_data(self, df: pd.DataFrame, date: str) -> pd.DataFrame:
        """
        预处理研报数据

        Args:
            df: 原始数据
            date: 日期

        Returns:
            DataFrame: 处理后的数据
        """
        # 重命名列
        column_mapping = {
            'SECUCODE': 'secucode',           # 证券代码
            'SECURITYNAME_ABBR': 'stock_name', # 证券简称
            'REPORTTITLE': 'report_title',    # 报告标题
            'BROKERNAME': 'broker_name',      # 券商名称
            'ANALYSTNAME': 'analyst_name',    # 分析师姓名
            'RATING': 'rating',              # 评级
            'TARGETPRICE': 'target_price',    # 目标价
            'PUBLISHDATE': 'publish_date',    # 发布日期
            'REPORTTYPE': 'report_type',      # 报告类型
            'INDUSTRY': 'industry',          # 所属行业
            'REMARKS': 'remarks',            # 备注
            'REPORTCODE': 'report_code'      # 报告代码
        }

        # 重命名列
        df = df.rename(columns={k: v for k, v in column_mapping.items() if k in df.columns})

        # 提取股票代码
        if 'secucode' in df.columns:
            df['code'] = df['secucode'].str.extract(r'(\d{6})')[0]

        # 数据类型转换
        date_fields = ['publish_date']
        for field in date_fields:
            if field in df.columns:
                df[field] = pd.to_datetime(df[field], errors='coerce')

        numeric_fields = ['target_price', 'rating']
        for field in numeric_fields:
            if field in df.columns:
                df[field] = pd.to_numeric(df[field], errors='coerce')

        # 标准化评级
        if 'rating' in df.columns:
            rating_map = {
                '买入': 'BUY',
                '增持': 'BUY',
                '推荐': 'BUY',
                '强烈推荐': 'STRONG BUY',
                '强推': 'STRONG BUY',
                '中性': 'HOLD',
                '持有': 'HOLD',
                '观望': 'HOLD',
                '卖出': 'SELL',
                '减持': 'SELL'
            }
            df['rating_standardized'] = df['rating'].map(rating_map)

        # 提取目标价类型
        if 'target_price' in df.columns:
            df['price_type'] = df['target_price'].apply(self._classify_price_type)

        # 数据清洗
        if 'code' in df.columns:
            # 确保股票代码格式正确
            df['code'] = df['code'].str.zfill(6)

            # 去除无效数据
            df = df.dropna(subset=['code', 'stock_name'])

        # 去重
        if 'code' in df.columns and 'publish_date' in df.columns:
            df = df.drop_duplicates(subset=['code', 'publish_date', 'broker_name'])

        return df

    def _classify_price_type(self, price: float) -> str:
        """
        分类目标价类型

        Args:
            price: 目标价

        Returns:
            str: 价格类型
        """
        if pd.isna(price) or price <= 0:
            return 'unknown'

        # 这里可以根据当前股价判断目标价类型
        # 实际应用中需要获取当前股价
        if price > 100:
            return 'high'
        elif price > 50:
            return 'medium'
        else:
            return 'low'

    def collect_historical(self, start_date: str, end_date: str) -> pd.DataFrame:
        """
        采集历史研报数据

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

            # 采集当日数据
            daily_data = self.collect(date_str)
            if daily_data is not None and not daily_data.empty:
                all_data.append(daily_data)
                logger.info(f"采集研报: {date_str}, {len(daily_data)} 条报告")
            else:
                logger.info(f"无研报数据: {date_str}")

            current_date += timedelta(days=1)

        if all_data:
            # 合并数据
            result = pd.concat(all_data, ignore_index=True)
            logger.info(f"研报历史数据采集完成: {len(result)} 条记录")
            return result
        else:
            logger.warning("没有采集到研报数据")
            return pd.DataFrame()

    def get_rating_summary(self, date: str = None) -> Dict[str, Any]:
        """
        获取评级摘要

        Args:
            date: 日期，默认为最新

        Returns:
            Dict: 评级摘要
        """
        try:
            if date is None:
                df = self.collect()
            else:
                df = self.collect(date)

            if df is None or df.empty or 'rating_standardized' not in df.columns:
                return {'error': '无法获取评级数据'}

            # 统计评级分布
            rating_stats = df['rating_standardized'].value_counts().to_dict()

            # 统计券商分布
            broker_stats = df['broker_name'].value_counts().head(10).to_dict()

            # 统计分析师分布
            analyst_stats = df['analyst_name'].value_counts().head(10).to_dict()

            summary = {
                'date': date or datetime.now().strftime('%Y-%m-%d'),
                'total_reports': len(df),
                'rating_distribution': rating_stats,
                'broker_distribution': broker_stats,
                'analyst_distribution': analyst_stats,
                'top_target_stocks': df.nlargest(10, 'target_price')[['stock_name', 'target_price', 'broker_name']].to_dict('records') if 'target_price' in df.columns else [],
                'industry_distribution': df['industry'].value_counts().head(5).to_dict() if 'industry' in df.columns else {}
            }

            return summary

        except Exception as e:
            logger.error(f"获取评级摘要失败: {e}")
            return {'error': str(e)}

    def get_broker_activity(self, date: str = None) -> pd.DataFrame:
        """
        获取券商研报活跃度

        Args:
            date: 日期，默认为最新

        Returns:
            DataFrame: 券商活跃度
        """
        try:
            if date is None:
                df = self.collect()
            else:
                df = self.collect(date)

            if df is None or df.empty:
                return pd.DataFrame()

            # 按券商统计
            broker_activity = df.groupby('broker_name').agg({
                'report_title': 'count',
                'rating': 'count',
                'target_price': 'count'
            }).rename(columns={
                'report_title': 'report_count',
                'rating': 'rating_count',
                'target_price': 'target_count'
            }).reset_index()

            # 计算活跃度评分
            broker_activity['activity_score'] = (
                broker_activity['report_count'] * 0.4 +
                broker_activity['rating_count'] * 0.3 +
                broker_activity['target_count'] * 0.3
            )

            # 排序
            broker_activity = broker_activity.sort_values('activity_score', ascending=False)

            logger.info(f"获取券商活跃度: {len(broker_activity)} 家券商")

            return broker_activity

        except Exception as e:
            logger.error(f"获取券商活跃度失败: {e}")
            return pd.DataFrame()

    def get_target_price_analysis(self, code: str) -> pd.DataFrame:
        """
        获取特定股票的目标价分析

        Args:
            code: 股票代码

        Returns:
            DataFrame: 目标价分析
        """
        try:
            # 获取最近30天的研报
            end_date = datetime.now()
            start_date = end_date - timedelta(days=30)

            df = self.collect_historical(
                start_date.strftime('%Y-%m-%d'),
                end_date.strftime('%Y-%m-%d')
            )

            if df is None or df.empty:
                return pd.DataFrame()

            # 筛选特定股票
            stock_reports = df[df['code'] == code]

            if not stock_reports.empty:
                logger.info(f"获取 {code} 目标价分析: {len(stock_reports)} 条研报")
                return stock_reports
            else:
                logger.warning(f"没有找到 {code} 的研报")
                return pd.DataFrame()

        except Exception as e:
            logger.error(f"获取目标价分析失败: {e}")
            return pd.DataFrame()

    def get_consensus_rating(self, code: str) -> Dict[str, Any]:
        """
        获取股票评级一致性

        Args:
            code: 股票代码

        Returns:
            Dict: 评级一致性分析
        """
        try:
            # 获取最近30天的研报
            end_date = datetime.now()
            start_date = end_date - timedelta(days=30)

            df = self.collect_historical(
                start_date.strftime('%Y-%m-%d'),
                end_date.strftime('%Y-%m-%d')
            )

            if df is None or df.empty or 'rating_standardized' not in df.columns:
                return {'error': '无法获取评级数据'}

            # 筛选特定股票
            stock_reports = df[df['code'] == code]

            if stock_reports.empty:
                return {'error': '没有找到该股票的研报'}

            # 统计评级分布
            rating_dist = stock_reports['rating_standardized'].value_counts().to_dict()

            # 计算评级一致性
            total_reports = len(stock_reports)
            buy_ratings = rating_dist.get('BUY', 0) + rating_dist.get('STRONG BUY', 0)
            sell_ratings = rating_dist.get('SELL', 0)
            hold_ratings = rating_dist.get('HOLD', 0)

            consistency = {
                'total_reports': total_reports,
                'buy_ratio': buy_ratings / total_reports if total_reports > 0 else 0,
                'sell_ratio': sell_ratings / total_reports if total_reports > 0 else 0,
                'hold_ratio': hold_ratings / total_reports if total_reports > 0 else 0,
                'rating_distribution': rating_dist,
                'average_target_price': stock_reports['target_price'].mean() if 'target_price' in stock_reports.columns else 0,
                'target_price_range': {
                    'min': stock_reports['target_price'].min() if 'target_price' in stock_reports.columns else 0,
                    'max': stock_reports['target_price'].max() if 'target_price' in stock_reports.columns else 0
                },
                'recent_reports': stock_reports.nlargest(5, 'publish_date')[['broker_name', 'analyst_name', 'rating', 'target_price']].to_dict('records')
            }

            return consistency

        except Exception as e:
            logger.error(f"获取评级一致性失败: {e}")
            return {'error': str(e)}

    def get_industry_research(self, industry: str, days: int = 30) -> pd.DataFrame:
        """
        获取行业研报

        Args:
            industry: 行业名称
            days: 统计天数

        Returns:
            DataFrame: 行业研报
        """
        try:
            # 获取最近N天的研报
            end_date = datetime.now()
            start_date = end_date - timedelta(days=days)

            df = self.collect_historical(
                start_date.strftime('%Y-%m-%d'),
                end_date.strftime('%Y-%m-%d')
            )

            if df is None or df.empty or 'industry' not in df.columns:
                return pd.DataFrame()

            # 筛选行业研报
            industry_reports = df[df['industry'] == industry]

            if not industry_reports.empty:
                logger.info(f"获取 {industry} 行业研报: {len(industry_reports)} 条报告")
                return industry_reports
            else:
                logger.warning(f"没有找到 {industry} 行业的研报")
                return pd.DataFrame()

        except Exception as e:
            logger.error(f"获取行业研报失败: {e}")
            return pd.DataFrame()

    def get_analyst_ranking(self, top_n: int = 20) -> pd.DataFrame:
        """
        获取分析师排名

        Args:
            top_n: 返回数量

        Returns:
            DataFrame: 分析师排名
        """
        try:
            # 获取最近30天的研报
            end_date = datetime.now()
            start_date = end_date - timedelta(days=30)

            df = self.collect_historical(
                start_date.strftime('%Y-%m-%d'),
                end_date.strftime('%Y-%m-%d')
            )

            if df is None or df.empty or 'analyst_name' not in df.columns:
                return pd.DataFrame()

            # 按分析师统计
            analyst_stats = df.groupby('analyst_name').agg({
                'report_title': 'count',
                'rating': 'count',
                'target_price': 'count'
            }).rename(columns={
                'report_title': 'report_count',
                'rating': 'rating_count',
                'target_price': 'target_count'
            }).reset_index()

            # 计算分析师评分
            analyst_stats['analyst_score'] = (
                analyst_stats['report_count'] * 0.3 +
                analyst_stats['rating_count'] * 0.4 +
                analyst_stats['target_count'] * 0.3
            )

            # 排序
            analyst_ranking = analyst_stats.nlargest(top_n, 'analyst_score')

            logger.info(f"获取分析师排名: {len(analyst_ranking)} 位分析师")

            return analyst_ranking

        except Exception as e:
            logger.error(f"获取分析师排名失败: {e}")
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
        broker = kwargs.get('broker')

        return self._collect_from_eastmoney(date, broker)