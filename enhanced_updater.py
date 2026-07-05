"""
增强版更新脚本 - 支持更多数据源
包含：龙虎榜、个股资金流、研报、行业板块、涨停池等
"""

import time
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path
import logging

from config import LOGS_DIR
from api import (
    get_all_stocks_quotes,
    get_sector_fund_flow,
    get_northbound_fund,
    get_financial_reports
)
from enhanced_api import (
    get_dragon_tiger_board,
    get_stock_fund_flow_120d,
    get_stock_reports,
    get_industry_comparison,
    get_stock_blocks,
    get_zhangting_pool,
    get_tonghuashun_hot,
    get_enhanced_stock_data,
    market_sentiment_analysis
)
from storage import (
    get_market_storage,
    get_sector_storage,
    get_northbound_storage,
    get_financials_storage
)

# 配置日志
logger = logging.getLogger(__name__)

# 创建专门的数据目录
ENHANCED_DATA_DIR = Path.home() / "a_stock_data_toolkit" / "data" / "enhanced"
ENHANCED_DATA_DIR.mkdir(parents=True, exist_ok=True)

class EnhancedStorage:
    """增强版数据存储类"""

    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def get_today_filename(self, prefix: str, ext: str = "parquet") -> Path:
        """获取今日数据文件名"""
        date_str = datetime.now().strftime('%Y%m%d')
        return self.data_dir / f"{prefix}_{date_str}.{ext}"

    def get_latest_file(self, prefix: str, ext: str = "parquet") -> Path:
        """获取最新数据文件"""
        pattern = f"{prefix}_*.{ext}"
        files = sorted(self.data_dir.glob(pattern), reverse=True)
        return files[0] if files else None

    def save_parquet(self, df: pd.DataFrame, filename: Path) -> bool:
        """保存为parquet"""
        if df.empty:
            return False
        try:
            df.to_parquet(filename, engine='pyarrow')
            return True
        except Exception as e:
            logger.error(f"保存失败 {filename}: {e}")
            return False

    def load_parquet(self, filename: Path) -> pd.DataFrame:
        """加载parquet"""
        if not filename.exists():
            return pd.DataFrame()
        try:
            return pd.read_parquet(filename)
        except Exception as e:
            logger.error(f"加载失败 {filename}: {e}")
            return pd.DataFrame()

# 创建存储实例
dragon_tiger_storage = EnhancedStorage(ENHANCED_DATA_DIR / "dragon_tiger")
fund_flow_storage = EnhancedStorage(ENHANCED_DATA_DIR / "fund_flow")
industry_storage = EnhancedStorage(ENHANCED_DATA_DIR / "industry")
report_storage = EnhancedStorage(ENHANCED_DATA_DIR / "reports")
zhangting_storage = EnhancedStorage(ENHANCED_DATA_DIR / "zhangting")
hot_stocks_storage = EnhancedStorage(ENHANCED_DATA_DIR / "hot_stocks")
sentiment_storage = EnhancedStorage(ENHANCED_DATA_DIR / "sentiment")

def update_dragon_tiger(trade_date: str = None) -> dict:
    """更新龙虎榜数据"""
    logger.info("开始更新龙虎榜数据...")
    start_time = time.time()

    try:
        df = get_dragon_tiger_board(trade_date)

        if df.empty:
            return {"success": False, "message": "无数据"}

        saved = dragon_tiger_storage.save_parquet(df, dragon_tiger_storage.get_today_filename("dragon_tiger"))
        elapsed = time.time() - start_time

        return {
            "success": saved,
            "message": f"更新了 {len(df)} 条龙虎榜记录",
            "count": len(df),
            "elapsed": elapsed,
            "top_net_buy": df.nlargest(5, 'net_buy_wan')[['name', 'net_buy_wan']].to_dict('records') if not df.empty else []
        }

    except Exception as e:
        logger.error(f"更新龙虎榜失败: {e}")
        return {"success": False, "message": f"错误: {e}"}

def update_industry_comparison() -> dict:
    """更新行业板块排名"""
    logger.info("开始更新行业板块排名...")
    start_time = time.time()

    try:
        df = get_industry_comparison()

        if df.empty:
            return {"success": False, "message": "无数据"}

        saved = industry_storage.save_parquet(df, industry_storage.get_today_filename("industry"))
        elapsed = time.time() - start_time

        return {
            "success": saved,
            "message": f"更新了 {len(df)} 个行业板块",
            "elapsed": elapsed,
            "top_industries": df.head(5)[['name', 'change_pct', 'up_count']].to_dict('records')
        }

    except Exception as e:
        logger.error(f"更新行业板块失败: {e}")
        return {"success": False, "message": f"错误: {e}"}

def update_zhangting_pool() -> dict:
    """更新涨停板池"""
    logger.info("开始更新涨停板池...")
    start_time = time.time()

    try:
        df = get_zhangting_pool()

        if df.empty:
            return {"success": False, "message": "无数据"}

        saved = zhangting_storage.save_parquet(df, zhangting_storage.get_today_filename("zhangting"))
        elapsed = time.time() - start_time

        return {
            "success": saved,
            "message": f"更新了 {len(df)} 只涨停股票",
            "elapsed": elapsed,
            "zt_stocks": df.head(10)[['name', 'pct', 'industry']].to_dict('records')
        }

    except Exception as e:
        logger.error(f"更新涨停板池失败: {e}")
        return {"success": False, "message": f"错误: {e}"}

def update_hot_stocks() -> dict:
    """更新同花顺热点"""
    logger.info("开始更新同花顺热点...")
    start_time = time.time()

    try:
        df = get_tonghuashun_hot()

        if df.empty:
            return {"success": False, "message": "无数据"}

        saved = hot_stocks_storage.save_parquet(df, hot_stocks_storage.get_today_filename("hot_stocks"))
        elapsed = time.time() - start_time

        return {
            "success": saved,
            "message": f"更新了 {len(df)} 只热点股票",
            "elapsed": elapsed,
            "hot_stocks": df.head(10)[['代码', '名称', '题材归因', '涨幅%']].to_dict('records')
        }

    except Exception as e:
        logger.error(f"更新热点股票失败: {e}")
        return {"success": False, "message": f"错误: {e}"}

def update_market_sentiment() -> dict:
    """更新市场情绪"""
    logger.info("开始更新市场情绪...")
    start_time = time.time()

    try:
        sentiment = market_sentiment_analysis()

        if not sentiment:
            return {"success": False, "message": "无数据"}

        # 保存为JSON
        filename = sentiment_storage.get_today_filename("sentiment", ext="json")
        import json
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(sentiment, f, ensure_ascii=False, indent=2, default=str)

        elapsed = time.time() - start_time

        return {
            "success": True,
            "message": "更新了市场情绪数据",
            "elapsed": elapsed,
            "zt_count": sentiment.get('zt_count', 0),
            "dragon_tiger_count": sentiment.get('dragon_tiger_count', 0),
            "hot_count": len(sentiment.get('hot_stocks', []))
        }

    except Exception as e:
        logger.error(f"更新市场情绪失败: {e}")
        return {"success": False, "message": f"错误: {e}"}

def update_individual_fund_flow(codes: list = None, max_codes: int = 50) -> dict:
    """更新个股资金流（批量）"""
    logger.info("开始更新个股资金流...")
    start_time = time.time()

    if not codes:
        # 默认获取市值前50只股票
        from api import get_all_stocks_quotes
        market = get_all_stocks_quotes()
        if not market.empty:
            codes = market.nlargest(50, 'mcap_yi')['code'].tolist()

    if not codes:
        return {"success": False, "message": "未找到股票代码"}

    try:
        all_data = []

        for i, code in enumerate(codes):
            logger.info(f"处理 {code} ({i+1}/{len(codes)})...")
            df = get_stock_fund_flow_120d(code)

            if not df.empty:
                df['code'] = code
                all_data.append(df)

            # 避免请求过快
            time.sleep(0.3)

        if all_data:
            combined = pd.concat(all_data, ignore_index=True)

            # 保存为分文件和汇总文件
            saved_count = 0
            for code in codes:
                df_code = combined[combined['code'] == code]
                if not df_code.empty:
                    filename = fund_flow_storage.data_dir / f"fund_flow_{code}.parquet"
                    if fund_flow_storage.save_parquet(df_code, filename):
                        saved_count += 1

            # 保存汇总文件
            summary_file = fund_flow_storage.get_today_filename("fund_flow_summary")
            summary_df = combined.groupby('code').agg({
                'main_net': 'sum',
                'net_flow_wan': 'sum'
            }).reset_index()
            fund_flow_storage.save_parquet(summary_df, summary_file)

            elapsed = time.time() - start_time

            return {
                "success": True,
                "message": f"更新了 {len(codes)} 只股票的资金流",
                "saved_count": saved_count,
                "elapsed": elapsed,
                "total_stocks": len(codes)
            }

    except Exception as e:
        logger.error(f"更新个股资金流失败: {e}")
        return {"success": False, "message": f"错误: {e}"}

def update_stock_reports(codes: list = None, max_pages: int = 2) -> dict:
    """更新股票研报"""
    logger.info("开始更新股票研报...")
    start_time = time.time()

    if not codes:
        # 默认获取一些热门股票
        codes = ['600519', '000858', '002475', '300750', '688981']

    try:
        all_reports = []

        for i, code in enumerate(codes):
            logger.info(f"获取 {code} 研报 ({i+1}/{len(codes)})...")
            reports = get_stock_reports(code, max_pages=max_pages)

            if reports:
                for report in reports:
                    report['code'] = code
                    all_reports.append(report)

            # 避免请求过快
            time.sleep(1)

        if all_reports:
            df = pd.DataFrame(all_reports)
            filename = report_storage.get_today_filename("reports")
            saved = report_storage.save_parquet(df, filename)

            elapsed = time.time() - start_time

            return {
                "success": saved,
                "message": f"更新了 {len(all_reports)} 篇研报",
                "report_count": len(all_reports),
                "elapsed": elapsed,
                "stocks_covered": len(codes)
            }

    except Exception as e:
        logger.error(f"更新研报失败: {e}")
        return {"success": False, "message": f"错误: {e}"}

def update_all_enhanced() -> dict:
    """更新所有增强数据"""
    logger.info("=" * 60)
    logger.info("开始全量更新增强数据")
    logger.info("=" * 60)

    results = {}

    # 1. 行业板块
    results['industry'] = update_industry_comparison()

    # 2. 龙虎榜
    results['dragon_tiger'] = update_dragon_tiger()

    # 3. 涨停板池
    results['zhangting'] = update_zhangting_pool()

    # 4. 热点股票
    results['hot_stocks'] = update_hot_stocks()

    # 5. 市场情绪
    results['sentiment'] = update_market_sentiment()

    # 6. 个股资金流（可选，耗时较长）
    # results['fund_flow'] = update_individual_fund_flow()

    # 7. 研报（可选，耗时较长）
    # results['reports'] = update_stock_reports()

    # 汇总
    logger.info("=" * 60)
    logger.info("增强数据更新汇总:")
    for name, result in results.items():
        status = "✓" if result.get('success') else "✗"
        logger.info(f"  {status} {name}: {result.get('message', 'N/A')}")
    logger.info("=" * 60)

    return results

def print_enhanced_summary(results: dict):
    """打印增强数据更新摘要"""
    print("\n" + "=" * 60)
    print("A股增强数据更新摘要")
    print("=" * 60)

    # 行业板块
    if results.get('industry', {}).get('success'):
        ind = results['industry']
        print(f"\n【行业板块】")
        print(f"  更新: {ind.get('message', '')}")
        print("  TOP 5 行业:")
        for i, sector in enumerate(ind.get('top_industries', [])[:5], 1):
            print(f"    {i}. {sector['name']}: {sector['change_pct']:.2f}% ({sector['up_count']}只上涨)")

    # 龙虎榜
    if results.get('dragon_tiger', {}).get('success'):
        dt = results['dragon_tiger']
        print(f"\n【龙虎榜】")
        print(f"  更新: {dt.get('message', '')}")
        print("  TOP 5 净买入:")
        for i, stock in enumerate(dt.get('top_net_buy', [])[:5], 1):
            print(f"    {i}. {stock['name']}: {stock['net_buy_wan']}万")

    # 涨停板
    if results.get('zhangting', {}).get('success'):
        zt = results['zhangting']
        print(f"\n【涨停板】")
        print(f"  更新: {zt.get('message', '')}")
        print("  TOP 10 涨停:")
        for i, stock in enumerate(zt.get('zt_stocks', [])[:10], 1):
            print(f"    {i}. {stock['name']}: {stock['pct']:.2f}%")

    # 热点股票
    if results.get('hot_stocks', {}).get('success'):
        hot = results['hot_stocks']
        print(f"\n【热点股票】")
        print(f"  更新: {hot.get('message', '')}")
        print("  TOP 5 热点:")
        for i, stock in enumerate(hot.get('hot_stocks', [])[:5], 1):
            print(f"    {i}. {stock['名称']} ({stock['代码']})")
            print(f"       题材: {stock['题材归因']} 涨幅: {stock['涨幅%']}%")

    # 市场情绪
    if results.get('sentiment', {}).get('success'):
        sent = results['sentiment']
        print(f"\n【市场情绪】")
        print(f"  涨停数: {sent.get('zt_count', 0)}")
        print(f"  龙虎榜: {sent.get('dragon_tiger_count', 0)}")
        print(f"  热点股: {sent.get('hot_count', 0)}")

    print("\n" + "=" * 60)

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="A股增强数据更新工具")
    parser.add_argument("--type", choices=["all", "industry", "dragon_tiger", "zhangting", "hot_stocks", "sentiment", "fund_flow", "reports"],
                        default="all", help="更新类型")
    parser.add_argument("--codes", nargs="*", help="指定股票代码")
    parser.add_argument("--max-pages", type=int, default=2, help="研报最大页数")

    args = parser.parse_args()

    if args.type == "all":
        results = update_all_enhanced()
        print_enhanced_summary(results)
    elif args.type == "industry":
        result = update_industry_comparison()
        print(result)
    elif args.type == "dragon_tiger":
        result = update_dragon_tiger()
        print(result)
    elif args.type == "zhangting":
        result = update_zhangting_pool()
        print(result)
    elif args.type == "hot_stocks":
        result = update_hot_stocks()
        print(result)
    elif args.type == "sentiment":
        result = update_market_sentiment()
        print(result)
    elif args.type == "fund_flow":
        result = update_individual_fund_flow(codes=args.codes)
        print(result)
    elif args.type == "reports":
        result = update_stock_reports(codes=args.codes, max_pages=args.max_pages)
        print(result)