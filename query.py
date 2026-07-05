"""
数据查询模块 - 便捷查询已保存的数据
"""

import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path

from storage import (
    get_market_storage,
    get_sector_storage,
    get_northbound_storage,
    get_financials_storage
)


class MarketQuery:
    """全市场行情查询"""

    def __init__(self):
        self.storage = get_market_storage()

    def latest(self) -> pd.DataFrame:
        """最新行情"""
        return self.storage.load_latest_market_quotes()

    def today(self) -> pd.DataFrame:
        """今日行情"""
        filename = self.storage.get_today_filename("market_quotes")
        return self.storage.load_parquet(filename)

    def by_code(self, code: str, days: int = 30) -> pd.DataFrame:
        """按代码查询（需要遍历历史文件）"""
        pattern = "market_quotes_*.parquet"
        files = sorted(self.storage.data_dir.glob(pattern), reverse=True)[:days]

        results = []
        for f in files:
            df = self.storage.load_parquet(f)
            if not df.empty:
                row = df[df['code'] == code]
                if not row.empty:
                    results.append(row)

        if results:
            return pd.concat(results, ignore_index=True)
        return pd.DataFrame()

    def top_movers(self, n: int = 10, direction: str = "up") -> pd.DataFrame:
        """涨跌幅榜"""
        df = self.latest()
        if df.empty or 'change_pct' not in df.columns:
            return pd.DataFrame()

        if direction == "up":
            return df.nlargest(n, 'change_pct')[['code', 'name', 'price', 'change_pct']]
        else:
            return df.nsmallest(n, 'change_pct')[['code', 'name', 'price', 'change_pct']]

    def search(self, keyword: str) -> pd.DataFrame:
        """按名称/代码搜索"""
        df = self.latest()
        if df.empty:
            return pd.DataFrame()

        # 按代码精确匹配
        exact = df[df['code'] == keyword]

        # 按名称模糊匹配
        fuzzy = df[df['name'].str.contains(keyword, na=False, case=False)]

        if not exact.empty:
            result = exact
        else:
            result = fuzzy

        return result[['code', 'name', 'price', 'change_pct', 'volume', 'mcap_yi']]

    def by_sector(self, industry: str) -> pd.DataFrame:
        """按行业筛选（需要额外数据源）"""
        # 这里只是一个接口示例，实际需要结合板块归属数据
        df = self.latest()
        if df.empty:
            return pd.DataFrame()
        # TODO: 实现行业筛选
        return df


class SectorFundQuery:
    """板块资金流查询"""

    def __init__(self):
        self.storage = get_sector_storage()

    def latest(self) -> pd.DataFrame:
        """最新数据"""
        return self.storage.load_latest_sector_fund()

    def top_inflows(self, n: int = 10, sector_type: str = None) -> pd.DataFrame:
        """资金流入榜"""
        df = self.latest()
        if df.empty or 'net_flow_yi' not in df.columns:
            return pd.DataFrame()

        if sector_type:
            df = df[df['type'] == sector_type]

        return df.nlargest(n, 'net_flow_yi')[['name', 'net_flow_yi', 'change_pct', 'type']]

    def top_outflows(self, n: int = 10, sector_type: str = None) -> pd.DataFrame:
        """资金流出榜"""
        df = self.latest()
        if df.empty or 'net_flow_yi' not in df.columns:
            return pd.DataFrame()

        if sector_type:
            df = df[df['type'] == sector_type]

        return df.nsmallest(n, 'net_flow_yi')[['name', 'net_flow_yi', 'change_pct', 'type']]

    def by_name(self, name: str) -> pd.DataFrame:
        """按板块名称查询"""
        df = self.latest()
        if df.empty:
            return pd.DataFrame()
        return df[df['name'].str.contains(name, na=False, case=False)]

    def industry_only(self) -> pd.DataFrame:
        """仅行业板块"""
        df = self.latest()
        if df.empty:
            return pd.DataFrame()
        return df[df['type'] == 'industry']

    def concept_only(self) -> pd.DataFrame:
        """仅概念板块"""
        df = self.latest()
        if df.empty:
            return pd.DataFrame()
        return df[df['type'] == 'concept']


class NorthboundQuery:
    """北向资金查询"""

    def __init__(self):
        self.storage = get_northbound_storage()

    def latest(self) -> dict:
        """最新快照"""
        return self.storage.load_latest_northbound()

    def history(self, days: int = 30) -> pd.DataFrame:
        """历史数据"""
        df = self.storage.load_northbound_history()
        if df.empty:
            return df
        return df.tail(days)

    def today(self) -> dict:
        """今日数据"""
        return self.latest()

    def summary(self, days: int = 20) -> dict:
        """统计摘要"""
        df = self.history(days)
        if df.empty:
            return {}

        latest = self.latest()
        if not latest:
            return {}

        # 计算累计净流入
        total_inflow = df['hgt'].sum() + df['sgt'].sum()

        return {
            "date": latest.get('date'),
            "hgt_yi": latest.get('hgt_yi'),
            "sgt_yi": latest.get('sgt_yi'),
            "total_yi": latest.get('total_yi'),
            "history_days": days,
            "total_inflow_yi": total_inflow,
        }


class FinancialsQuery:
    """季度财报查询"""

    def __init__(self):
        self.storage = get_financials_storage()

    def latest(self) -> pd.DataFrame:
        """最新财报"""
        return self.storage.load_latest_financials()

    def by_code(self, code: str) -> pd.DataFrame:
        """按代码查询历史财报"""
        history_file = self.storage.data_dir / "financials_all.parquet"
        if not history_file.exists():
            return pd.DataFrame()

        df = pd.read_parquet(history_file)
        code = str(code).zfill(6)
        return df[df['code'] == code].sort_values('report_date', ascending=False)

    def by_report_date(self, date: str) -> pd.DataFrame:
        """按报告期查询"""
        df = self.latest()
        if df.empty:
            return pd.DataFrame()
        return df[df['report_date'] == date]

    def top_eps(self, n: int = 10, min_revenue: float = 0) -> pd.DataFrame:
        """EPS榜"""
        df = self.latest()
        if df.empty:
            return pd.DataFrame()

        if min_revenue > 0:
            df = df[df['revenue_yi'] >= min_revenue]

        return df.nlargest(n, 'eps')[['code', 'name', 'eps', 'roe_pct', 'revenue_yi', 'profit_yi']]

    def top_roe(self, n: int = 10, min_revenue: float = 0) -> pd.DataFrame:
        """ROE榜"""
        df = self.latest()
        if df.empty:
            return pd.DataFrame()

        if min_revenue > 0:
            df = df[df['revenue_yi'] >= min_revenue]

        return df.nlargest(n, 'roe_pct')[['code', 'name', 'roe_pct', 'eps', 'revenue_yi', 'profit_yi']]

    def search(self, keyword: str) -> pd.DataFrame:
        """按名称/代码搜索"""
        df = self.latest()
        if df.empty:
            return pd.DataFrame()

        exact = df[df['code'] == keyword.zfill(6)]
        fuzzy = df[df['name'].str.contains(keyword, na=False, case=False)]

        if not exact.empty:
            result = exact
        else:
            result = fuzzy

        return result[['code', 'name', 'report_date', 'eps', 'roe_pct', 'revenue_yi', 'profit_yi']]


# 便捷函数
def get_market_query() -> MarketQuery:
    return MarketQuery()


def get_sector_query() -> SectorFundQuery:
    return SectorFundQuery()


def get_northbound_query() -> NorthboundQuery:
    return NorthboundQuery()


def get_financials_query() -> FinancialsQuery:
    return FinancialsQuery()


# 快速查询函数
def get_stock_quote(code: str) -> pd.DataFrame:
    """快速查询单只股票最新行情"""
    mq = get_market_query()
    return mq.search(code)


def get_sector_flow(name: str) -> pd.DataFrame:
    """快速查询单个板块资金流"""
    sq = get_sector_query()
    return sq.by_name(name)


def get_northbound_summary(days: int = 20) -> dict:
    """快速获取北向资金摘要"""
    nq = get_northbound_query()
    return nq.summary(days)


def get_stock_financials(code: str) -> pd.DataFrame:
    """快速查询单只股票历史财报"""
    fq = get_financials_query()
    return fq.by_code(code)