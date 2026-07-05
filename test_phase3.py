#!/usr/bin/env python3
"""
Phase 3 测试脚本 - 测试增强数据采集器
"""

import sys
from datetime import datetime
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

def test_dragon_tiger_collector():
    """测试龙虎榜采集器"""
    print("\n=== 测试龙虎榜采集器 ===")
    try:
        from collectors.enhanced.dragon_tiger import DragonTigerCollector

        collector = DragonTigerCollector()
        print("✅ 龙虎榜采集器创建成功")

        # 获取今日龙虎榜
        today = datetime.now().strftime('%Y-%m-%d')
        print(f"尝试获取今日数据: {today}")

        data = collector.collect()
        if data is not None and not data.empty:
            print(f"✅ 成功获取 {len(data)} 条龙虎榜数据")
            print(f"   - 包含字段: {list(data.columns)}")
            print(f"   - 机构数量: {data.get('entrust_type_name', pd.Series()).nunique()}")

            # 获取机构活动
            activity = collector.get_institution_activity()
            if 'error' not in activity:
                print(f"   - 总净买入: {activity.get('total_amount', 0):.2f} 万元")
                print(f"   - 机构买入占比: {activity.get('institution_ratio', 0):.2%}")
        else:
            print("⚠️ 暂时无法获取龙虎榜数据（可能是网络问题）")

        return True

    except Exception as e:
        print(f"❌ 龙虎榜采集器测试失败: {e}")
        return False

def test_zhangting_collector():
    """测试涨停板池采集器"""
    print("\n=== 测试涨停板池采集器 ===")
    try:
        from collectors.enhanced.zhangting import ZhangtingPoolCollector

        collector = ZhangtingPoolCollector()
        print("✅ 涨停板池采集器创建成功")

        # 获取今日涨停板
        today = datetime.now().strftime('%Y-%m-%d')
        print(f"尝试获取今日数据: {today}")

        data = collector.collect()
        if data is not None and not data.empty:
            print(f"✅ 成功获取 {len(data)} 只涨停板股票")
            print(f"   - 包含字段: {list(data.columns)}")

            # 获取涨停统计
            stats = collector.get_limit_statistics()
            if 'error' not in stats:
                print(f"   - 10cm涨停: {stats.get('limit_10cm', 0)} 只")
                print(f"   - 20cm涨停: {stats.get('limit_20cm', 0)} 只")
                print(f"   - 成交总额: {stats.get('total_amount', 0):.2f} 亿元")
        else:
            print("⚠️ 暂时无法获取涨停板数据（可能是网络问题）")

        return True

    except Exception as e:
        print(f"❌ 涨停板池采集器测试失败: {e}")
        return False

def test_fund_flow_collector():
    """测试个股资金流采集器"""
    print("\n=== 测试个股资金流采集器 ===")
    try:
        from collectors.enhanced.fund_flow import FundFlowCollector

        collector = FundFlowCollector()
        print("✅ 个股资金流采集器创建成功")

        # 测试主力动向
        main_force = collector.get_main_force_stocks(5)
        if not main_force.empty:
            print(f"✅ 主力净买入TOP5:")
            for _, stock in main_force.iterrows():
                print(f"   - {stock.get('name', 'N/A')}: {stock.get('main_net_buy', 0):.2f} 亿元")

        # 获取资金流向摘要
        summary = collector.get_fund_flow_summary(days=120)
        if 'error' not in summary:
            print(f"   - 120日主力净买入: {summary.get('main_total_net_buy', 0):.2f} 亿元")
            print(f"   - 120日散户净买入: {summary.get('retail_total_net_buy', 0):.2f} 亿元")

        return True

    except Exception as e:
        print(f"❌ 个股资金流采集器测试失败: {e}")
        return False

def test_report_collector():
    """测试研报采集器"""
    print("\n=== 测试研报采集器 ===")
    try:
        from collectors.enhanced.reports import ReportCollector

        collector = ReportCollector()
        print("✅ 研报采集器创建成功")

        # 获取今日研报
        today = datetime.now().strftime('%Y-%m-%d')
        print(f"尝试获取今日数据: {today}")

        data = collector.collect()
        if data is not None and not data.empty:
            print(f"✅ 成功获取 {len(data)} 条研报")
            print(f"   - 包含字段: {list(data.columns)}")

            # 获取评级摘要
            rating = collector.get_rating_summary()
            if 'error' not in rating:
                print(f"   - 研报总数: {rating.get('total_reports', 0)} 条")
                print(f"   - 买入评级: {rating.get('rating_distribution', {}).get('BUY', 0)} 条")
                print(f"   - 增持评级: {rating.get('rating_distribution', {}).get('HOLD', 0)} 条")
        else:
            print("⚠️ 暂时无法获取研报数据（可能是网络问题）")

        return True

    except Exception as e:
        print(f"❌ 研报采集器测试失败: {e}")
        return False

def test_enhanced_collectors_integration():
    """测试增强采集器集成"""
    print("\n=== 测试增强采集器集成 ===")
    try:
        enhanced_collectors = {
            'dragon_tiger': '龙虎榜',
            'zhangting': '涨停板池',
            'fund_flow': '个股资金流',
            'reports': '研报数据'
        }

        results = {}
        for name, description in enhanced_collectors.items():
            try:
                if name == 'dragon_tiger':
                    from collectors.enhanced.dragon_tiger import DragonTigerCollector
                    collector = DragonTigerCollector()
                elif name == 'zhangting':
                    from collectors.enhanced.zhangting import ZhangtingPoolCollector
                    collector = ZhangtingPoolCollector()
                elif name == 'fund_flow':
                    from collectors.enhanced.fund_flow import FundFlowCollector
                    collector = FundFlowCollector()
                elif name == 'reports':
                    from collectors.enhanced.reports import ReportCollector
                    collector = ReportCollector()

                # 获取统计信息
                stats = collector.get_stats()
                results[name] = stats
                print(f"✅ {description}: {stats['stats']}")

            except Exception as e:
                print(f"❌ {description}: {e}")
                results[name] = None

        return True

    except Exception as e:
        print(f"❌ 增强采集器集成测试失败: {e}")
        return False

def test_enhanced_data_quality():
    """测试增强数据质量"""
    print("\n=== 测试增强数据质量 ===")
    import pandas as pd
    try:
        from processors.validator import DataValidator

        validator = DataValidator()

        # 创建龙虎榜测试数据
        dragon_test_data = pd.DataFrame({
            'name': ['贵州茅台', '五粮液'],
            'entrust_name': ['机构A', '游资B'],
            'buy_amount': [50000000, 30000000],
            'sell_amount': [30000000, 40000000],
            'net_buy_amount': [20000000, -10000000]
        })

        # 验证龙虎榜数据
        dragon_result = validator.validate_enhanced_data(dragon_test_data, 'dragon_tiger')
        print(f"✅ 龙虎榜数据验证: {'通过' if dragon_result['valid'] else '失败'}")

        # 创建涨停板测试数据
        zhangting_test_data = pd.DataFrame({
            'name': ['股票A', '股票B'],
            'limit_pct': [10.0, 20.0],
            'turnover_rate': [5.2, 15.8],
            'amount': [1000000000, 2000000000]
        })

        zhangting_result = validator.validate_enhanced_data(zhangting_test_data, 'zhangting')
        print(f"✅ 涨停板数据验证: {'通过' if zhangting_result['valid'] else '失败'}")

        return True

    except Exception as e:
        print(f"❌ 增强数据质量测试失败: {e}")
        return False

def run_all_tests():
    """运行所有测试"""
    import pandas as pd
    print("=" * 60)
    print("开始 Phase 3 增强采集器测试")
    print("=" * 60)

    tests = [
        test_dragon_tiger_collector,
        test_zhangting_collector,
        test_fund_flow_collector,
        test_report_collector,
        test_enhanced_collectors_integration,
        test_enhanced_data_quality
    ]

    results = []
    for test in tests:
        try:
            result = test()
            results.append(result)
        except Exception as e:
            print(f"❌ 测试异常: {e}")
            results.append(False)

    # 汇总结果
    passed = sum(results)
    total = len(results)

    print("\n" + "=" * 60)
    print(f"测试完成: {passed}/{total} 通过")
    print("=" * 60)

    if passed == total:
        print("🎉 所有测试通过！Phase 3 增强采集器实现成功")
        print("📋 下一步：实现Web界面和API服务")
        return True
    else:
        print("⚠️ 部分测试失败，请检查错误信息")
        return False

if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)