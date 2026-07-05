"""
演示脚本 - 展示A股数据工具包的分析功能
"""

import sys
from pathlib import Path
import pandas as pd
from datetime import datetime

# 添加当前目录到Python路径
sys.path.insert(0, str(Path(__file__).parent))

def demo_market_analysis():
    """演示市场分析功能"""
    print("📊 市场分析演示")
    print("-" * 50)

    try:
        from analysis import generate_daily_analysis, MarketMoodAnalyzer
        from enhanced_api import market_sentiment_analysis

        # 生成市场情绪
        mood_analyzer = MarketMoodAnalyzer()
        sentiment = mood_analyzer.analyze_market_mood()

        print(f"市场整体情绪: {sentiment['overall']}")
        print(f"风险水平: {sentiment['risk_level']}")
        print(f"广度状态: {sentiment['breadth']['status']}")

        # 生成投资建议
        suggestion = mood_analyzer.generate_investment_suggestion()
        print(f"\n投资建议: {suggestion}")

    except Exception as e:
        print(f"⚠️ 市场分析需要先运行更新脚本")

def demo_valuation_analysis():
    """演示估值分析"""
    print("\n💰 估值分析演示")
    print("-" * 50)

    try:
        from analysis import analyze_stock_valuation, ValuationAnalyzer

        # 分析几只热门股票
        stocks_to_analyze = ['600519', '000858', '002475', '300750']

        analyzer = ValuationAnalyzer()
        for code in stocks_to_analyze:
            valuation = analyzer.valuation_framework(code)
            if valuation and valuation.get('name'):
                print(f"\n{valuation['name']} ({code}):")
                print(f"  估值状态: {valuation.get('valuation_status', 'N/A')}")
                print(f"  建议: {valuation.get('recommendation', 'N/A')}")
                if valuation.get('analysis'):
                    print("  分析要点:")
                    for point in valuation['analysis'][:2]:  # 只显示前2点
                        print(f"    - {point}")

    except Exception as e:
        print(f"⚠️ 估值分析需要财务数据，请先运行更新")

def demo_sector_analysis():
    """演示板块分析"""
    print("\n🏢 板块分析演示")
    print("-" * 50)

    try:
        from enhanced_api import get_industry_comparison
        from analysis import SectorAnalyzer

        # 行业板块排名
        industries = get_industry_comparison(20)
        if not industries.empty:
            print("TOP 10 行业板块:")
            for i, (_, ind) in enumerate(industries.head(10).iterrows(), 1):
                print(f"  {i}. {ind['name']}: {ind['change_pct']:.2f}% "
                      f"(涨:{ind['up_count']} 跌:{ind['down_count']})")

        # 板块轮动信号
        sector_analyzer = SectorAnalyzer()
        rotation = sector_analyzer.get_sector_rotation_signal()

        if not rotation.empty:
            print(f"\n板块轮动信号:")
            print(f"  领涨: {rotation.iloc[0]['name']}")
            print(f"  领跌: {rotation.iloc[-1]['name']}")

    except Exception as e:
        print(f"⚠️ 板块分析需要行业数据")

def demo_sentiment_analysis():
    """演示情绪分析"""
    print("\n😊 市场情绪分析演示")
    print("-" * 50)

    try:
        from enhanced_api import market_sentiment_analysis

        sentiment = market_sentiment_analysis()

        print(f"涨停板: {sentiment.get('zt_count', 0)} 只")
        print(f"龙虎榜: {sentiment.get('dragon_tiger_count', 0)} 条")

        if sentiment.get('zt_list'):
            print("\n涨停股票 TOP5:")
            for stock in sentiment['zt_list'][:5]:
                print(f"  {stock['name']}: {stock['pct']:.2f}% ({stock['industry']})")

        if sentiment.get('hot_stocks'):
            print("\n同花顺热点 TOP3:")
            for stock in sentiment['hot_stocks'][:3]:
                print(f"  {stock['名称']} - {stock['题材归因']}")

    except Exception as e:
        print(f"⚠️ 情绪分析需要实时数据")

def demo_high_roe_screening():
    """演示高ROE筛选"""
    print("\n🔍 高ROE股票筛选演示")
    print("-" * 50)

    try:
        from analysis import find_high_roe_stocks

        # 筛选条件
        high_roe = find_high_roe_stocks(min_roe=15, min_revenue=10)

        if not high_roe.empty:
            print(f"找到 {len(high_roe)} 只高ROE股票:")

            for _, stock in high_roe.head(5).iterrows():
                print(f"  {stock['name']}({stock['code']}): "
                      f"ROE={stock['roe_pct']:.1f}% "
                      f"EPS={stock['eps']:.2f} "
                      f"营收={stock['revenue_yi']:.1f}亿")
        else:
            print("暂无符合条件的股票")

    except Exception as e:
        print(f"⚠️ 需要财务数据才能筛选")

def demo_technical_analysis():
    """演示技术分析"""
    print("\n📈 技术分析演示")
    print("-" * 50)

    try:
        from analysis import TechnicalAnalyzer

        # 创建技术分析器
        tech = TechnicalAnalyzer()

        print("技术分析功能:")
        print("  - 支撑阻力位分析")
        print("  - 成交量分析")
        print("  - RSI指标计算")
        print("  - 移动平均线")
        print("\n使用示例:")
        print("  from analysis import TechnicalAnalyzer")
        print("  tech = TechnicalAnalyzer()")
        print("  # 需要获取K线数据后才能进行技术分析")

    except Exception as e:
        print(f"⚠️ 技术分析需要历史K线数据")

def main():
    """主演示函数"""
    print("=" * 70)
    print("📈 A股数据工具包 - 分析功能演示")
    print("=" * 70)

    # 提示用户
    print("\n💡 注意：部分功能需要先运行更新脚本获取数据")
    print("   python updater.py --type all")
    print("   python enhanced_updater.py --type all")
    print()

    # 演示各个功能
    demo_market_analysis()
    demo_valuation_analysis()
    demo_sector_analysis()
    demo_sentiment_analysis()
    demo_high_roe_screening()
    demo_technical_analysis()

    print("\n" + "=" * 70)
    print("✅ 演示完成！")
    print("\n💡 下一步:")
    print("   1. 运行 'python updater.py --type all' 获取基础数据")
    print("   2. 运行 'python enhanced_updater.py --type all' 获取增强数据")
    print("   3. 查看 data/ 目录下的数据文件")
    print("   4. 在自己的代码中导入使用相关模块")
    print("=" * 70)

if __name__ == "__main__":
    main()