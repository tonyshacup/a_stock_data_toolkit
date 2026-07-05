"""
API 接口模块 - 基于 a-stock-data 技能封装
包含：全市场行情、板块资金流、北向资金、季度财报
"""

import time
import random
import requests
import json
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional
import pandas as pd

# 导入配置
from config import USER_AGENT, EM_MIN_INTERVAL

# ── 东财防封：全局节流 + 会话复用 ────────────────────────────────────
_EM_SESSION = requests.Session()
_EM_SESSION.headers.update({"User-Agent": USER_AGENT})
_em_last_call = [0.0]

# 导入 mootdx
try:
    from mootdx.quotes import Quotes

    # TDX 服务器列表
    _TDX_SERVERS = [
        ('119.97.185.59', 7709), ('124.70.133.119', 7709), ('116.205.183.150', 7709),
        ('123.60.73.44', 7709), ('116.205.163.254', 7709), ('121.36.225.169', 7709),
        ('123.60.70.228', 7709), ('124.71.9.153', 7709), ('110.41.147.114', 7709),
        ('124.71.187.122', 7709),
    ]

    def _probe(ip, port, timeout=2.0):
        """TCP 握手探测"""
        try:
            import socket
            with socket.create_connection((ip, port), timeout=timeout):
                return True
        except Exception:
            return False

    def tdx_client(market='std'):
        """创建 mootdx 客户端"""
        for ip, port in _TDX_SERVERS:
            if _probe(ip, port):
                return Quotes.factory(market=market, server=(ip, port))
        try:
            return Quotes.factory(market=market, bestip=True)
        except Exception:
            pass
        try:
            return Quotes.factory(market=market)
        except Exception as e:
            raise RuntimeError(f"所有 mootdx 服务器不可达: {e}")

except ImportError:
    print("[WARN] mootdx 未安装，部分功能将不可用")
    tdx_client = None


def em_get(url: str, params: dict = None, headers: dict = None,
           timeout: int = 15, **kwargs):
    """东财统一请求入口：自动节流 + 复用 session"""
    wait = EM_MIN_INTERVAL - (time.time() - _em_last_call[0])
    if wait > 0:
        time.sleep(wait + random.uniform(0.1, 0.5))
    try:
        return _EM_SESSION.get(url, params=params, headers=headers, timeout=timeout, **kwargs)
    finally:
        _em_last_call[0] = time.time()


# ── 工具函数 ───────────────────────────────────────────────────────

def get_prefix(code: str) -> str:
    """6位代码 → 市场前缀"""
    if code.startswith(("6", "9")):
        return "sh"
    elif code.startswith("8"):
        return "bj"
    else:
        return "sz"


def normalize_code(code: str) -> str:
    """归一化股票代码为纯6位"""
    code = code.strip()
    code = re.sub(r'^(SH|SZ|BJ)?', '', code.upper())
    code = re.sub(r'\.(SH|SZ|BJ)$', '', code)
    return code


# ── 1. 全市场行情数据 ───────────────────────────────────────────────

def get_all_stocks_quotes(use_tdx: bool = True) -> pd.DataFrame:
    """
    获取全市场行情数据（推荐用mootdx，不封IP）
    返回: DataFrame(含 code, name, price, change_pct, vol, amount, pe, pb, mcap 等)
    """
    print("[INFO] 获取全市场行情数据...")

    if use_tdx and tdx_client:
        try:
            # 使用 mootdx 获取全市场快照
            client = tdx_client()
            # 获取所有股票列表
            stocks = client.stocks(market=1)  # 上海
            stocks.extend(client.stocks(market=0))  # 深圳

            print(f"[INFO] 找到 {len(stocks)} 只股票，开始拉行情...")

            data = []
            batch_size = 100
            for i in range(0, len(stocks), batch_size):
                batch = stocks[i:i+batch_size]
                codes = [s['code'] for s in batch]

                # 批量拉行情
                quotes = client.quotes(symbol=codes)

                for q in quotes:
                    data.append({
                        'code': str(q['code']).zfill(6),
                        'name': q['name'],
                        'price': q['price'] / 100,  # mootdx 价格是*100
                        'open': q['open'] / 100,
                        'high': q['high'] / 100,
                        'low': q['low'] / 100,
                        'last_close': q['last_close'] / 100,
                        'volume': q['vol'],
                        'amount': q['amount'],
                        'time': q['servertime']
                    })

                if i % 500 == 0:
                    print(f"[INFO] 已处理 {i+len(batch)}/{len(stocks)} 只")

            df = pd.DataFrame(data)
            if not df.empty:
                df['date'] = datetime.now().strftime('%Y-%m-%d')
                # 计算涨跌幅
                df['change_pct'] = ((df['price'] / df['last_close'] - 1) * 100).round(2)
                df['change_amt'] = (df['price'] - df['last_close']).round(2)
            return df

        except Exception as e:
            print(f"[WARN] mootdx 获取失败: {e}，尝试备用方案")

    # 备用：使用腾讯财经API (不封IP)
    print("[INFO] 使用腾讯财经API...")
    try:
        # 先获取股票列表（从东财）
        url = "https://push2.eastmoney.com/api/qt/clist/get"
        params = {
            "pn": "1", "pz": "5000", "po": "1", "np": "1",
            "fltt": "2", "invt": "2",
            "fs": "m:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23,m:0+t:81+s:2048",  # A股全市场
            "fields": "f1,f2,f3,f4,f5,f6,f7,f8,f9,f10,f12,f13,f14,f15,f16,f17,f18,f20,f21,f23,f24,f25,f26,f2,f38,f39,f40,f41,f46,f47,f48,f60,f61,f62,f64,f65,f66,f67,f70,f71,f72,f73,f74,f75,f76,f78,f79,f80,f81,f82,f84,f85,f86,f87,f88,f89,f90,f91,f92,f93,f94,f95,f96,f97,f98,f99,f100,f101,f102,f103,f104,f105,f106,f107,f108,f109,f110,f111,f112,f113,f114,f115,f116,f117,f118,f119,f120,f121,f122,f123,f124,f125,f126,f127,f128,f129,f130,f131,f132,f133,f134,f135,f136,f137,f138,f139,f140,f141,f142,f143,f144,f145,f146,f147,f148,f149,f150,f151,f152,f153,f154,f155,f156,f157,f158,f159,f160,f161,f162,f163,f164,f165,f166,f167,f168,f169,f170,f171,f172,f173,f174,f175,f176,f177,f178,f179,f180,f181,f182,f183,f184,f185,f186,f187,f188,f189,f190,f191,f192,f193,f194,f195,f196,f197,f198,f199,f200",
        }
        r = em_get(url, params=params, headers={"User-Agent": USER_AGENT}, timeout=30)
        d = r.json()

        items = d.get("data", {}).get("diff", [])
        data = []
        for item in items:
            data.append({
                'code': str(item.get("f12", "")).zfill(6),
                'name': item.get("f14", ""),
                'price': item.get("f2", 0) / 100,  # 东财价格是*100
                'open': item.get("f17", 0) / 100,
                'high': item.get("f15", 0) / 100,
                'low': item.get("f16", 0) / 100,
                'last_close': item.get("f18", 0) / 100,
                'volume': item.get("f5", 0),
                'amount': item.get("f6", 0),
                'change_pct': item.get("f3", 0),
                'change_amt': item.get("f4", 0) / 100,
                'pe_ttm': item.get("f9", 0) / 100,
                'pb': item.get("f23", 0) / 100,
                'mcap_yi': item.get("f116", 0) / 100000000,  # 转为亿
                'turnover_pct': item.get("f8", 0) / 100,
            })

        df = pd.DataFrame(data)
        df['date'] = datetime.now().strftime('%Y-%m-%d')
        return df

    except Exception as e:
        print(f"[ERROR] 获取全市场行情失败: {e}")
        return pd.DataFrame()


# ── 2. 板块资金流数据 ───────────────────────────────────────────────

def get_sector_fund_flow() -> pd.DataFrame:
    """
    获取板块资金流数据（行业+概念）
    返回: DataFrame(含 code, name, type, main_net_in, main_net_out, flow_pct 等)
    """
    print("[INFO] 获取板块资金流数据...")

    results = []

    # 行业板块
    try:
        url = "https://push2.eastmoney.com/api/qt/clist/get"
        params = {
            "pn": "1", "pz": "200", "po": "1", "np": "1",
            "fltt": "2", "invt": "2",
            "fs": "m:90+t:2",  # 东财行业
            "fields": "f1,f2,f3,f12,f13,f14,f62,f184,f204,f205,f124,f1,f2,f3",
        }
        r = em_get(url, params=params, headers={"User-Agent": USER_AGENT}, timeout=15)
        d = r.json()

        for item in d.get("data", {}).get("diff", []):
            results.append({
                'code': item.get("f12", ""),
                'name': item.get("f14", ""),
                'type': 'industry',
                'change_pct': item.get("f3", 0),
                'main_net_in': item.get("f62", 0) / 100000000,  # 转为亿
                'main_net_out': item.get("f184", 0) / 100000000,
                'flow_pct': item.get("f204", 0),
            })

    except Exception as e:
        print(f"[WARN] 获取行业板块资金流失败: {e}")

    # 概念板块
    try:
        url = "https://push2.eastmoney.com/api/qt/clist/get"
        params = {
            "pn": "1", "pz": "500", "po": "1", "np": "1",
            "fltt": "2", "invt": "2",
            "fs": "m:90+t:3",  # 东财概念
            "fields": "f1,f2,f3,f12,f13,f14,f62,f184,f204,f205",
        }
        r = em_get(url, params=params, headers={"User-Agent": USER_AGENT}, timeout=15)
        d = r.json()

        for item in d.get("data", {}).get("diff", []):
            results.append({
                'code': item.get("f12", ""),
                'name': item.get("f14", ""),
                'type': 'concept',
                'change_pct': item.get("f3", 0),
                'main_net_in': item.get("f62", 0) / 100000000,
                'main_net_out': item.get("f184", 0) / 100000000,
                'flow_pct': item.get("f204", 0),
            })

    except Exception as e:
        print(f"[WARN] 获取概念板块资金流失败: {e}")

    df = pd.DataFrame(results)
    if not df.empty:
        df['date'] = datetime.now().strftime('%Y-%m-%d')
        df['net_flow_yi'] = df['main_net_in'] - df['main_net_out']

    return df


# ── 3. 北向资金数据 ───────────────────────────────────────────────

def get_northbound_fund() -> Dict:
    """
    获取北向资金实时数据 + 自缓存历史
    返回: {date, hgt_yi, sgt_yi, total_yi, history: DataFrame}
    """
    print("[INFO] 获取北向资金数据...")

    cache_file = Path.home() / ".tradingagents" / "cache" / "northbound_daily.csv"
    cache_file.parent.mkdir(parents=True, exist_ok=True)

    # 实时分钟级数据
    try:
        url = "https://data.hexin.cn/market/hsgtApi/method/dayChart/"
        r = requests.get(url, headers={
            "User-Agent": USER_AGENT,
            "Host": "data.hexin.cn",
            "Referer": "https://data.hexin.cn/",
        }, timeout=15)
        d = r.json()

        times = d.get("time", [])
        hgt = d.get("hgt", [])
        sgt = d.get("sgt", [])

        n = len(times)
        df_realtime = pd.DataFrame({
            "time": times,
            "hgt_yi": hgt[:n] + [None] * (n - len(hgt)),
            "sgt_yi": sgt[:n] + [None] * (n - len(sgt)),
        })

        # 获取最新收盘值
        last_row = df_realtime.dropna().iloc[-1] if not df_realtime.empty else None
        hgt_close = float(last_row['hgt_yi']) if last_row is not None else 0
        sgt_close = float(last_row['sgt_yi']) if last_row is not None else 0

        # 保存/更新今日数据到缓存
        today = datetime.now().strftime('%Y-%m-%d')
        rows = {}
        if cache_file.exists():
            for line in cache_file.read_text().strip().split("\n")[1:]:
                parts = line.split(",")
                if len(parts) == 3:
                    rows[parts[0]] = line
        rows[today] = f"{today},{hgt_close},{sgt_close}"

        with open(cache_file, "w") as f:
            f.write("date,hgt,sgt\n")
            for d in sorted(rows.keys()):
                f.write(rows[d] + "\n")

        # 读取历史
        df_history = pd.read_csv(cache_file)

        return {
            "date": today,
            "hgt_yi": hgt_close,
            "sgt_yi": sgt_close,
            "total_yi": hgt_close + sgt_close,
            "realtime": df_realtime,
            "history": df_history,
        }

    except Exception as e:
        print(f"[WARN] 获取北向资金失败: {e}")
        return {"date": None, "hgt_yi": 0, "sgt_yi": 0, "total_yi": 0, "history": pd.DataFrame()}


# ── 4. 季度财报数据 ───────────────────────────────────────────────

def get_financial_reports(codes: List[str] = None, max_stocks: int = 100) -> pd.DataFrame:
    """
    获取季度财报数据（默认前100只热门股，或指定股票列表）
    返回: DataFrame(含 code, name, date, report_date, eps, roe, revenue, profit 等)
    """
    print("[INFO] 获取季度财报数据...")

    if not codes:
        # 默认获取市值前100只股票
        print("[INFO] 未指定股票，获取市值前100只...")
        try:
            url = "https://push2.eastmoney.com/api/qt/clist/get"
            params = {
                "pn": "1", "pz": "100", "po": "1", "np": "1",
                "fltt": "2", "invt": "2",
                "fs": "m:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23",  # A股
                "fields": "f1,f2,f3,f12,f13,f14,f116",
                "sortColumns": "f116",  # 按市值排序
                "sortTypes": "-1",
            }
            r = em_get(url, params=params, headers={"User-Agent": USER_AGENT}, timeout=15)
            d = r.json()
            codes = [item.get("f12", "") for item in d.get("data", {}).get("diff", [])]
        except Exception as e:
            print(f"[WARN] 获取股票列表失败: {e}")
            codes = []

    if not codes:
        return pd.DataFrame()

    print(f"[INFO] 获取 {len(codes)} 只股票的财报数据...")
    data = []

    # 使用 mootdx 获取财务快照（速度快）
    if tdx_client:
        try:
            client = tdx_client()

            for i, code in enumerate(codes):
                try:
                    fin = client.finance(symbol=code)
                    if fin:
                        data.append({
                            'code': str(code).zfill(6),
                            'name': fin.get('name', ''),
                            'date': datetime.now().strftime('%Y-%m-%d'),
                            'report_date': fin.get('report_date', ''),
                            'eps': fin.get('eps', 0),
                            'roe': fin.get('roe', 0),
                            'revenue': fin.get('income', 0),  # 主营收入
                            'profit': fin.get('profit', 0),    # 净利润
                            'total_assets': fin.get('total_assets', 0),
                            'total_liab': fin.get('total_liab', 0),
                            'bvps': fin.get('bvps', 0),        # 每股净资产
                            'total_shares': fin.get('zongguben', 0),      # 总股本
                            'float_shares': fin.get('liutongguben', 0),   # 流通股本
                        })
                except Exception as e:
                    print(f"[WARN] 获取 {code} 财报失败: {e}")

                if i % 20 == 0:
                    print(f"[INFO] 已处理 {i+1}/{len(codes)} 只")

                # 限流，避免请求过快
                time.sleep(0.1)

        except Exception as e:
            print(f"[WARN] mootdx 获取财报失败: {e}")

    df = pd.DataFrame(data)
    if not df.empty:
        df['roe_pct'] = df['roe'] * 100  # 转为百分比
        df['revenue_yi'] = df['revenue'] / 100000000  # 转为亿
        df['profit_yi'] = df['profit'] / 100000000

    return df


# ── 5. 指数数据（可选） ───────────────────────────────────────────

def get_index_quotes(indices: List[str] = None) -> pd.DataFrame:
    """
    获取主要指数行情
    返回: DataFrame(含 code, name, price, change_pct 等)
    """
    if indices is None:
        indices = ["000001", "000300", "399001", "399006", "000688", "000852"]  # 上证、沪深300、深成指、创业板、科创50、中证1000

    print(f"[INFO] 获取指数数据: {indices}")

    prefixed = []
    for idx in indices:
        if idx.startswith("0"):
            prefixed.append(f"sz{idx}")
        else:
            prefixed.append(f"sh{idx}")

    url = f"https://qt.gtimg.cn/q={','.join(prefixed)}"
    req = requests.Request(url)
    req.add_header("User-Agent", "Mozilla/5.0")
    with requests.Session() as s:
        resp = s.send(req.prepare(), timeout=10)

    data = []
    for line in resp.text.decode("gbk").strip().split(";"):
        if not line.strip() or "=" not in line or '"' not in line:
            continue
        vals = line.split('"')[1].split("~")
        if len(vals) < 34:
            continue

        code = line.split("=")[0].split("_")[-1]
        data.append({
            'code': code,
            'name': vals[1],
            'price': float(vals[3]) if vals[3] else 0,
            'change_pct': float(vals[32]) if vals[32] else 0,
            'change_amt': float(vals[31]) if vals[31] else 0,
            'high': float(vals[33]) if vals[33] else 0,
            'low': float(vals[34]) if vals[34] else 0,
            'vol': float(vals[36]) if vals[36] else 0,
            'amount': float(vals[37]) if vals[37] else 0,
            'date': datetime.now().strftime('%Y-%m-%d'),
        })

    return pd.DataFrame(data)