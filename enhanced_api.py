"""
增强版A股数据API - 基于a-stock-data技能扩展
添加更多数据源：龙虎榜、个股资金流、研报、涨停池、行业板块等
"""

import time
import random
import requests
import json
import re
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Union
from api import em_get, normalize_code, USER_AGENT, EM_MIN_INTERVAL
import logging

logger = logging.getLogger(__name__)

# === 东财防封：全局节流 ===
_EM_SESSION = requests.Session()
_EM_SESSION.headers.update({"User-Agent": USER_AGENT})
_em_last_call = [0.0]

def em_get_enhanced(url: str, params: dict = None, headers: dict = None,
                    timeout: int = 15, **kwargs):
    """增强版东财请求入口"""
    wait = EM_MIN_INTERVAL - (time.time() - _em_last_call[0])
    if wait > 0:
        time.sleep(wait + random.uniform(0.1, 0.5))
    try:
        return _EM_SESSION.get(url, params=params, headers=headers, timeout=timeout, **kwargs)
    finally:
        _em_last_call[0] = time.time()

# === 1. 龙虎榜数据 ===

def get_dragon_tiger_board(trade_date: str = None, min_net_buy: float = None) -> pd.DataFrame:
    """
    全市场龙虎榜
    trade_date: YYYY-MM-DD，默认当日
    min_net_buy: 净买入下限（万元），None 不过滤
    """
    if trade_date is None:
        trade_date = datetime.now().strftime('%Y-%m-%d')

    # 东财数据中心统一查询
    url = "https://datacenter-web.eastmoney.com/api/data/v1/get"
    params = {
        "reportName": "RPT_DAILYBILLBOARD_DETAILSNEW",
        "columns": "ALL",
        "filter": f"(TRADE_DATE>='{trade_date}')(TRADE_DATE<='{trade_date}')",
        "pageSize": "500",
        "sortColumns": "BILLBOARD_NET_AMT",
        "sortTypes": "-1",
    }

    try:
        r = em_get_enhanced(url, params=params, timeout=15)
        data = r.json()
        rows = data.get("result", {}).get("data", [])

        if not rows:
            return pd.DataFrame()

        df = pd.DataFrame(rows)
        # 数据清洗
        df['code'] = df['SECURITY_CODE'].astype(str).str.zfill(6)
        df['name'] = df['SECURITY_NAME_ABBR']
        df['net_buy_wan'] = (df['BILLBOARD_NET_AMT'] / 10000).round(1)
        df['buy_wan'] = (df['BILLBOARD_BUY_AMT'] / 10000).round(1)
        df['sell_wan'] = (df['BILLBOARD_SELL_AMT'] / 10000).round(1)
        df['turnover_pct'] = round(df['TURNOVERRATE'].astype(float), 2)
        df['change_pct'] = round(df['CHANGE_RATE'].astype(float), 2)

        # 过滤
        if min_net_buy:
            df = df[df['net_buy_wan'] >= min_net_buy]

        return df[[
            'code', 'name', 'reason', 'net_buy_wan', 'buy_wan', 'sell_wan',
            'turnover_pct', 'change_pct', 'CLOSE_PRICE'
        ]]

    except Exception as e:
        logger.error(f"获取龙虎榜失败: {e}")
        return pd.DataFrame()

# === 2. 个股资金流（120日） ===

def get_stock_fund_flow_120d(code: str) -> pd.DataFrame:
    """
    个股资金流（120日）
    返回 date, main_net, small_net, mid_net, large_net, super_net
    """
    code = normalize_code(code)
    market_code = 1 if code.startswith("6") else 0

    url = "https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get"
    params = {
        "secid": f"{market_code}.{code}",
        "fields1": "f1,f2,f3,f7",
        "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63,f64,f65",
        "lmt": "120",
    }

    try:
        r = em_get_enhanced(url, params=params, timeout=15)
        d = r.json()
        klines = d.get("data", {}).get("klines", [])

        data = []
        for line in klines:
            parts = line.split(",")
            if len(parts) >= 7:
                data.append({
                    'date': parts[0],
                    'main_net': float(parts[1]) if parts[1] != "-" else 0,
                    'small_net': float(parts[2]) if parts[2] != "-" else 0,
                    'mid_net': float(parts[3]) if parts[3] != "-" else 0,
                    'large_net': float(parts[4]) if parts[4] != "-" else 0,
                    'super_net': float(parts[5]) if parts[5] != "-" else 0,
                })

        df = pd.DataFrame(data)
        if not df.empty:
            df['net_flow_wan'] = df['main_net'] / 10000
            df['date'] = pd.to_datetime(df['date'])

        return df

    except Exception as e:
        logger.error(f"获取个股资金流失败: {e}")
        return pd.DataFrame()

# === 3. 东财研报 ===

def get_stock_reports(code: str, max_pages: int = 5) -> List[Dict]:
    """
    获取股票研报列表
    返回: [{"title", "publishDate", "orgSName", "infoCode", ...}]
    """
    code = normalize_code(code)

    url = "https://reportapi.eastmoney.com/report/list"
    all_records = []

    for page in range(1, max_pages + 1):
        params = {
            "industryCode": "*",
            "pageSize": "100",
            "industry": "*",
            "rating": "*",
            "ratingChange": "*",
            "beginTime": "2000-01-01",
            "endTime": "2030-01-01",
            "pageNo": str(page),
            "qType": "0",  # 0=个股研报, 1=行业研报
            "code": code,
        }

        try:
            r = em_get_enhanced(
                url, params=params,
                headers={"Referer": "https://data.eastmoney.com/"},
                timeout=30
            )
            d = r.json()
            rows = d.get("data") or []
            if not rows:
                break
            all_records.extend(rows)

            if page >= (d.get("TotalPage", 1) or 1):
                break

        except Exception as e:
            logger.warning(f"获取研报第{page}页失败: {e}")
            break

    return all_records

# === 4. 行业板块排名 ===

def get_industry_comparison(top_n: int = 50) -> pd.DataFrame:
    """
    行业板块涨跌幅排名
    返回: rank, name, change_pct, up_count, down_count, leader
    """
    url = "https://push2.eastmoney.com/api/qt/clist/get"
    params = {
        "pn": "1",
        "pz": "100",
        "po": "1",
        "np": "1",
        "fltt": "2",
        "invt": "2",
        "fs": "m:90+t:2",  # 东财行业
        "fields": "f2,f3,f4,f12,f13,f14,f104,f105,f128,f136,f140,f141,f207",
    }

    try:
        r = em_get_enhanced(url, params=params, timeout=15)
        d = r.json()
        items = d.get("data", {}).get("diff", [])

        if not items:
            return pd.DataFrame()

        data = []
        for i, item in enumerate(items):
            data.append({
                'rank': i + 1,
                'name': item.get("f14", ""),
                'change_pct': item.get("f3", 0),
                'code': item.get("f12", ""),
                'up_count': item.get("f104", 0),
                'down_count': item.get("f105", 0),
                'leader': item.get("f140", ""),
                'leader_change': item.get("f136", 0),
            })

        df = pd.DataFrame(data)
        return df.head(top_n)

    except Exception as e:
        logger.error(f"获取行业板块排名失败: {e}")
        return pd.DataFrame()

# === 5. 个股所属板块 ===

def get_stock_blocks(code: str) -> Dict:
    """
    个股所属板块（行业+概念+地域）
    返回: {total, boards: [{"name", "code", "change_pct", "lead_stock"}], concept_tags}
    """
    code = normalize_code(code)
    market_code = 1 if code.startswith("6") else 0

    url = "https://push2.eastmoney.com/api/qt/slist/get"
    params = {
        "fltt": "2",
        "invt": "2",
        "secid": f"{market_code}.{code}",
        "spt": "3",
        "pi": "0",
        "pz": "200",
        "po": "1",
        "fields": "f12,f14,f3,f128",
    }

    try:
        r = em_get_enhanced(url, params=params, headers={"Referer": "https://quote.eastmoney.com/"}, timeout=15)
        d = r.json()

        diff = (d.get("data") or {}).get("diff", {}) or {}
        items = diff.values() if isinstance(diff, dict) else diff

        boards = []
        for it in items:
            boards.append({
                "name": it.get("f14", ""),
                "code": it.get("f12", ""),
                "change_pct": it.get("f3", ""),
                "lead_stock": it.get("f128", ""),
            })

        return {
            "total": len(boards),
            "boards": boards,
            "concept_tags": [b["name"] for b in boards],
        }

    except Exception as e:
        logger.error(f"获取个股板块归属失败: {e}")
        return {"total": 0, "boards": [], "concept_tags": []}

# === 6. 涨停板池（东财） ===

def get_zhangting_pool(date: str = None) -> pd.DataFrame:
    """
    涨停板池
    date: YYYYMMDD，默认当日
    """
    if date is None:
        date = datetime.now().strftime('%Y%m%d')

    # 东财涨停板API
    url = "https://push2ex.eastmoney.com/api/qt/clist/get"
    params = {
        "pn": "1",
        "pz": "500",
        "po": "1",
        "np": "1",
        "fltt": "2",
        "invt": "2",
        "fs": "wz.ztzt",  # 涨停状态
        "fields": "f1,f2,f3,f12,f13,f14,f62,f184,f204,f205,f136,f140,f22,f128,f167,f168",
        "sortColumns": "f3",
        "sortTypes": "-1",
    }

    try:
        r = em_get_enhanced(url, params=params, timeout=15)
        d = r.json()
        items = d.get("data", {}).get("diff", [])

        if not items:
            return pd.DataFrame()

        data = []
        for item in items:
            # 判断涨停状态（东财需要特殊处理）
            ztf = item.get("f167") or 0  # 涨停价
            change_pct = item.get("f3", 0)

            # 如果涨跌幅>=9.8且为正，判断为涨停
            if change_pct >= 9.8 and change_pct > 0:
                data.append({
                    'code': item.get("f12", ""),
                    'name': item.get("f14", ""),
                    'price': (item.get("f2", 0) / 100) or 0,
                    'pct': round(change_pct, 2),
                    'limit_price': (ztf / 100) or 0,
                    'amount': item.get("f6", 0),
                    'turnover': round((item.get("f8", 0) / 100), 2),
                    'industry': item.get("f128", ""),
                })

        df = pd.DataFrame(data)
        return df

    except Exception as e:
        logger.error(f"获取涨停板池失败: {e}")
        return pd.DataFrame()

# === 7. 同花顺热点 ===

def get_tonghuashun_hot(date: str = None) -> pd.DataFrame:
    """
    同花顺当日强势股 + 题材归因
    """
    if date is None:
        date = datetime.now().strftime('%Y-%m-%d')

    url = f"http://zx.10jqka.com.cn/event/api/getharden/date/{date}/orderby/date/orderway/desc/charset/GBK/"

    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/117.0.0.0 Safari/537.36"
        }
        r = requests.get(url, headers=headers, timeout=10)
        data = r.json()

        if data.get("errocode", 0) != 0:
            logger.error(f"同花顺热点错误: {data.get('errormsg', '')}")
            return pd.DataFrame()

        rows = data.get("data", [])
        if not rows:
            return pd.DataFrame()

        df = pd.DataFrame(rows)
        # 字段重命名
        rename_map = {
            "name": "名称",
            "code": "代码",
            "reason": "题材归因",
            "zhangfu": "涨幅%",
            "huanshou": "换手率%",
            "chengjiaoe": "成交额",
            "chengjiaoliang": "成交量",
            "ddejingliang": "大单净量",
            "close": "收盘价",
            "zhangdie": "涨跌额",
            "market": "市场",
        }
        df = df.rename(columns=rename_map)
        df['代码'] = df['代码'].astype(str).str.zfill(6)

        return df

    except Exception as e:
        logger.error(f"获取同花顺热点失败: {e}")
        return pd.DataFrame()

# === 8. 融资融券数据 ===

def get_margin_trading(code: str, days: int = 30) -> pd.DataFrame:
    """
    融资融券明细
    返回 date, rzye(融资余额), rzmre(融资买入), rqye(融券余额)
    """
    url = "https://datacenter-web.eastmoney.com/api/data/v1/get"
    params = {
        "reportName": "RPTA_WEB_RZRQ_GGMX",
        "columns": "ALL",
        "filter": f'(SCODE="{code}")',
        "pageSize": str(days),
        "sortColumns": "DATE",
        "sortTypes": "-1",
    }

    try:
        r = em_get_enhanced(url, params=params, timeout=15)
        data = r.json()
        rows = data.get("result", {}).get("data", [])

        df = pd.DataFrame(rows)
        if not df.empty:
            df['date'] = pd.to_datetime(df['DATE']).dt.strftime('%Y-%m-%d')
            df['rzye_yi'] = df['RZYE'] / 100000000  # 融资余额（亿）
            df['rzmre_yi'] = df['RZMRE'] / 100000000  # 融资买入额（亿）
            df['rqye_yi'] = df['RQYE'] / 100000000  # 融券余额（亿）

        return df[['date', 'rzye_yi', 'rzmre_yi', 'rqye_yi']]

    except Exception as e:
        logger.error(f"获取融资融券失败: {e}")
        return pd.DataFrame()

# === 9. 股东户数变化 ===

def get_holder_num_change(code: str, days: int = 10) -> pd.DataFrame:
    """
    股东户数变化
    返回 date, holder_num, change_ratio, avg_shares
    """
    url = "https://datacenter-web.eastmoney.com/api/data/v1/get"
    params = {
        "reportName": "RPT_HOLDERNUMLATEST",
        "columns": "ALL",
        "filter": f'(SECURITY_CODE="{code}")',
        "pageSize": str(days),
        "sortColumns": "END_DATE",
        "sortTypes": "-1",
    }

    try:
        r = em_get_enhanced(url, params=params, timeout=15)
        data = r.json()
        rows = data.get("result", {}).get("data", [])

        df = pd.DataFrame(rows)
        if not df.empty:
            df['date'] = pd.to_datetime(df['END_DATE']).dt.strftime('%Y-%m-%d')
            df['holder_num'] = df['HOLDER_NUM'].astype(int)
            df['change_ratio'] = df['HOLDER_NUM_RATIO'].astype(float)
            df['avg_shares'] = df['AVG_FREE_SHARES'].astype(int)

        return df[['date', 'holder_num', 'change_ratio', 'avg_shares']]

    except Exception as e:
        logger.error(f"获取股东户数变化失败: {e}")
        return pd.DataFrame()

# === 10. 个股分钟级资金流 ===

def get_stock_fund_flow_minute(code: str) -> pd.DataFrame:
    """
    个股分钟级资金流（盘中）
    返回 time, main_net, small_net, mid_net, large_net, super_net
    """
    code = normalize_code(code)
    market_code = 1 if code.startswith("6") else 0

    url = "https://push2.eastmoney.com/api/qt/stock/fflow/kline/get"
    params = {
        "secid": f"{market_code}.{code}",
        "klt": 1,
        "fields1": "f1,f2,f3,f7",
        "fields2": "f51,f52,f53,f54,f55,f56,f57",
    }

    try:
        r = em_get_enhanced(
            url, params=params,
            headers={"Referer": "https://quote.eastmoney.com/"},
            timeout=10
        )
        d = r.json()
        klines = d.get("data", {}).get("klines", [])

        data = []
        for line in klines:
            parts = line.split(",")
            if len(parts) >= 6:
                data.append({
                    'time': parts[0],
                    'main_net': float(parts[1]) if parts[1] != "-" else 0,
                    'small_net': float(parts[2]) if parts[2] != "-" else 0,
                    'mid_net': float(parts[3]) if parts[3] != "-" else 0,
                    'large_net': float(parts[4]) if parts[4] != "-" else 0,
                    'super_net': float(parts[5]) if parts[5] != "-" else 0,
                })

        df = pd.DataFrame(data)
        if not df.empty:
            df['main_net_wan'] = df['main_net'] / 10000

        return df

    except Exception as e:
        logger.error(f"获取分钟级资金流失败: {e}")
        return pd.DataFrame()

# === 批量获取功能 ===

def get_enhanced_stock_data(codes: List[str]) -> Dict[str, Dict]:
    """
    批量获取增强版股票数据
    返回 {code: {"blocks", "reports", "fund_flow_120d", "margin_trading", "holder_num"}}
    """
    results = {}

    for i, code in enumerate(codes):
        print(f"[{i+1}/{len(codes)}] 处理 {code}...")

        try:
            results[code] = {
                "blocks": get_stock_blocks(code),
                "reports": get_stock_reports(code, max_pages=2),  # 限制页数避免请求过慢
                "fund_flow_120d": get_stock_fund_flow_120d(code),
                "margin_trading": get_margin_trading(code, days=5),
                "holder_num": get_holder_num_change(code, days=5),
            }

            # 避免请求过快
            time.sleep(0.5)

        except Exception as e:
            logger.error(f"获取 {code} 增强数据失败: {e}")
            results[code] = {}

    return results

# === 市场情绪分析 ===

def market_sentiment_analysis() -> Dict:
    """
    市场情绪分析
    返回涨停数量、跌停数量、炸板率、行业热点等
    """
    sentiment = {}

    # 涨停板
    zt = get_zhangting_pool()
    sentiment['zt_count'] = len(zt)
    sentiment['zt_list'] = zt[['code', 'name', 'price', 'pct', 'industry']].to_dict('records')

    # 龙虎榜
    dtb = get_dragon_tiger_board(min_net_buy=1000)  # 净买入>1000万
    sentiment['dragon_tiger_count'] = len(dtb)
    sentiment['dragon_tiger_top'] = dtb.head(10)[['name', 'net_buy_wan', 'reason']].to_dict('records')

    # 行业板块
    industry = get_industry_comparison(20)
    sentiment['industry_top'] = industry.head(10).to_dict('records')

    # 同花顺热点
    hot = get_tonghuashun_hot()
    if not hot.empty:
        sentiment['hot_stocks'] = hot[['代码', '名称', '题材归因', '涨幅%']].head(10).to_dict('records')

    return sentiment