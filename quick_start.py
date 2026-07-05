"""
快速启动脚本 - A股数据工具包
一键初始化和演示主要功能
"""

import os
import sys
from pathlib import Path
from datetime import datetime
import pandas as pd

# 添加当前目录到Python路径
sys.path.insert(0, str(Path(__file__).parent))

def print_banner():
    """打印欢迎横幅"""
    print("=" * 70)
    print("📈 A股全栈数据工具包 V2.0")
    print("基于 a-stock-data 技能增强 - 支持每日全市场行情、")
    print("    板块资金流、北向资金、季度财报及更多数据源")
    print("=" * 70)

def check_dependencies():
    """检查依赖是否安装"""
    print("\n📦 检查依赖...")
    missing = []

    required = ['mootdx', 'requests', 'pandas', 'pyarrow']
    optional = ['matplotlib', 'seaborn']

    for pkg in required:
        try:
            __import__(pkg)
            print(f"  ✓ {pkg}")
        except ImportError:
            print(f"  ✗ {pkg} - 缺失")
            missing.append(pkg)

    for pkg in optional:
        try:
            __import__(pkg)
            print(f"  ✓ {pkg} (可选)")
        except ImportError:
            print(f"  ✗ {pkg} (可选)")

    if missing:
        print(f"\n❌ 缺少依赖: {missing}")
        print("请运行: pip install " + " ".join(missing))
        return False

    return True

def create_directories():
    """创建必要的目录"""
    print("\n📁 创建目录结构...")
    dirs = ['data', 'data/market', 'data/sector_fund', 'data/northbound',
            'data/financials', 'data/enhanced', 'logs', 'reports']

    for dir_name in dirs:
        dir_path = Path(dir_name)
        dir_path.mkdir(parents=True, exist_ok=True)
        print(f"  ✓ {dir_path}")

def run_demo():
    """运行演示"""
    print("\n🚀 开始演示...")

    try:
        # 导入模块
        from api import get_all_stocks_quotes, get_sector_fund_flow, get_northbound_fund, get_financial_reports
        from query import get_market_query, get_sector_query, get_northbound_query, get_financials_query
        from enhanced_api import get_industry_comparison, get_zhangting_pool, get_dragon_tiger_board
        from analysis import generate_daily_analysis, analyze_stock_valuation, find_high_roe_stocks

        print("\n=== 1. 获取全市场行情 ===")
        # 注意：这里可能需要较长时间或网络条件
        print("   获取最新行情（10只股票示例）...")
        mq = get_market_query()
        market_data = mq.latest()
        if not market_data.empty:
            print(f"   ✓ 成功获取 {len(market_data)} 只股票数据")
            print(f"   示例: {market_data.iloc[0]['name']}({market_data.iloc[0]['code']})")
        else:
            print("   ⚠ 暂时无法获取行情数据")

        print("\n=== 2. 获取行业板块 ===")
        industries = get_industry_comparison(5)
        if not industries.empty:
            print("   ✓ 成功获取行业板块数据")
            print("   TOP 3 行业:")
            for _, ind in industries.head(3).iterrows():
                print(f"     {ind['name']}: {ind['change_pct']:.2f}%")
        else:
            print("   ⚠ 暂时无法获取行业数据")

        print("\n=== 3. 估值分析演示 ===")
        # 分析茅台
        valuation = analyze_stock_valuation('600519')
        if valuation and valuation.get('name'):
            print(f"   ✓ 分析: {valuation['name']}({valuation['code']})")
            print(f"   估值状态: {valuation.get('valuation_status', 'N/A')}")
            print("   分析步骤:")
            for step in valuation.get('analysis', [])[:3]:  # 只显示前3步
                print(f"     - {step}")

        print("\n=== 4. 筛选高ROE股票 ===")
        high_roe = find_high_roe_stocks(min_roe=20, min_revenue=20)
        if not high_roe.empty:
            print(f"   ✓ 找到 {len(high_roe)} 只高ROE股票")
            print("   TOP 3:")
            for _, stock in high_roe.head(3).iterrows():
                print(f"     {stock['name']}: ROE={stock['roe_pct']:.1f}% PE={stock.get('pe', 'N/A')}")
        else:
            print("   ⚠ 暂时无法获取财务数据")

        print("\n🎉 演示完成！")
        return True

    except Exception as e:
        print(f"\n❌ 演示过程中出错: {e}")
        return False

def show_usage():
    """显示使用说明"""
    print("\n📖 使用说明:")
    print("\n1. 手动更新数据:")
    print("   python updater.py --type all          # 更新所有数据")
    print("   python updater.py --type market       # 只更新行情")
    print("   python enhanced_updater.py --type all # 更新增强数据")

    print("\n2. 定时更新:")
    print("   crontab -e")
    print("   */15 9-16 * * 1-5 cd ~/a_stock_data_toolkit && python schedule_update.py --auto")

    print("\n3. 数据查询:")
    print("   from query import get_market_query")
    print("   mq = get_market_query()")
    print("   mq.top_movers(10)  # 涨幅榜")

    print("\n4. 分析功能:")
    print("   from analysis import generate_daily_analysis")
    print("   generate_daily_analysis()  # 日报")

    print("\n5. 增强数据:")
    print("   python enhanced_updater.py --type zhangting  # 涨停板")
    print("   python enhanced_updater.py --type sentiment # 市场情绪")

def main():
    """主函数"""
    print_banner()

    # 检查依赖
    if not check_dependencies():
        input("\n按回车键继续（或按Ctrl+C退出）...")

    # 创建目录
    create_directories()

    # 运行演示
    demo_success = run_demo()

    # 显示使用说明
    show_usage()

    print("\n" + "=" * 70)
    if demo_success:
        print("✅ 初始化成功！工具已就绪")
    else:
        print("⚠️  部分功能需要网络连接或安装额外依赖")
    print("=" * 70)

    # 询问是否要立即更新数据
    try:
        choice = input("\n是否立即开始更新数据？(y/N): ").strip().lower()
        if choice == 'y':
            print("\n🔄 开始更新基础数据...")
            os.system("python updater.py --type all")

            print("\n🔄 开始更新增强数据...")
            os.system("python enhanced_updater.py --type all")
    except KeyboardInterrupt:
        pass

if __name__ == "__main__":
    main()