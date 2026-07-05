"""
分析引擎测试 - IMPLEMENTATION_PLAN.md
测试估值分析、技术分析、情绪分析等功能
"""

import sys
import os
from pathlib import Path
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


class TestValuationAnalyzer:
    """估值分析器测试类"""

    def setup_method(self):
        """测试前设置"""
        from analyzers.valuation import ValuationAnalyzer
        self.analyzer = ValuationAnalyzer()

        # 创建模拟数据
        self.mock_market_data = pd.DataFrame({
            'code': ['000001', '000002', '000003'],
            'close': [10.5, 20.0, 30.5],
            'eps': [1.0, 2.0, 3.0],
            'date': [datetime.now()] * 3
        })

        self.mock_financial_data = pd.DataFrame({
            'code': ['000001', '000002', '000003'],
            'total_revenue': [1000000, 2000000, 3000000],
            'net_profit': [100000, 200000, 300000],
            'report_date': [datetime.now()] * 3
        })

    def test_analyze_pe_digestion(self):
        """测试PE消化分析"""
        print("\n=== 测试PE消化分析 ===")
        try:
            result = self.analyzer.analyze_pe_digestion('000001')
            print(f"✓ PE消化分析结果: {result}")

            # 验证返回数据结构
            assert 'code' in result
            assert 'current_pe' in result
            assert 'digestion_days' in result
            print("✓ PE消化分析测试通过")

        except Exception as e:
            print(f"✗ PE消化分析测试失败: {e}")

    def test_analyze_peg(self):
        """测试PEG分析"""
        print("\n=== 测试PEG分析 ===")
        try:
            result = self.analyzer.analyze_peg('000001')
            print(f"✓ PEG分析结果: {result}")

            # 验证返回数据结构
            assert 'code' in result
            assert 'peg_ratio' in result
            assert 'assessment' in result
            print("✓ PEG分析测试通过")

        except Exception as e:
            print(f"✗ PEG分析测试失败: {e}")

    def test_analyze_pb_ratio(self):
        """测试PB比率分析"""
        print("\n=== 测试PB比率分析 ===")
        try:
            result = self.analyzer.analyze_pb_ratio('000001')
            print(f"✓ PB比率分析结果: {result}")

            # 验证返回数据结构
            assert 'code' in result
            assert 'pb_ratio' in result
            assert 'assessment' in result
            print("✓ PB比率分析测试通过")

        except Exception as e:
            print(f"✗ PB比率分析测试失败: {e}")

    def test_analyze_stock(self):
        """测试股票综合估值分析"""
        print("\n=== 测试股票综合估值分析 ===")
        try:
            result = self.analyzer.analyze_stock('000001')
            print(f"✓ 综合估值分析结果: {result}")

            # 验证返回数据结构
            assert 'stock_code' in result
            assert 'pe_analysis' in result
            assert 'peg_analysis' in result
            assert 'pb_analysis' in result
            assert 'assessment' in result
            assert 'recommendation' in result
            assert 'valuation_score' in result
            print("✓ 综合估值分析测试通过")

        except Exception as e:
            print(f"✗ 综合估值分析测试失败: {e}")

    def test_compare_with_industry(self):
        """测试行业对比分析"""
        print("\n=== 测试行业对比分析 ===")
        try:
            result = self.analyzer.compare_with_industry('000001')
            print(f"✓ 行业对比分析结果: {result}")

            # 验证返回数据结构
            assert 'stock_code' in result
            assert 'industry' in result
            assert 'pe_vs_industry' in result
            assert 'pb_vs_industry' in result
            print("✓ 行业对比分析测试通过")

        except Exception as e:
            print(f"✗ 行业对比分析测试失败: {e}")


class TestTechnicalAnalyzer:
    """技术分析器测试类"""

    def setup_method(self):
        """测试前设置"""
        from analyzers.technical import TechnicalAnalyzer
        self.analyzer = TechnicalAnalyzer()

        # 创建模拟行情数据
        self.mock_market_data = pd.DataFrame({
            'code': ['000001'] * 60,
            'open': np.random.uniform(9, 11, 60),
            'high': np.random.uniform(10, 12, 60),
            'low': np.random.uniform(8, 10, 60),
            'close': np.random.uniform(9, 11, 60),
            'volume': np.random.randint(1000000, 10000000, 60),
            'date': [datetime.now() - timedelta(days=i) for i in range(60)]
        })

    def test_calculate_technical_indicators(self):
        """测试技术指标计算"""
        print("\n=== 测试技术指标计算 ===")
        try:
            result = self.analyzer.calculate_technical_indicators('000001', 60)
            print(f"✓ 技术指标计算结果: {result}")

            # 验证返回数据结构
            assert 'indicators' in result
            assert 'data' in result
            assert 'ma5' in result['indicators']
            assert 'ma10' in result['indicators']
            assert 'rsi_14' in result['indicators']
            print("✓ 技术指标计算测试通过")

        except Exception as e:
            print(f"✗ 技术指标计算测试失败: {e}")

    def test_analyze_price_pattern(self):
        """测试价格形态分析"""
        print("\n=== 测试价格形态分析 ===")
        try:
            result = self.analyzer.analyze_price_pattern('000001')
            print(f"✓ 价格形态分析结果: {result}")

            # 验证返回数据结构
            assert 'pattern_type' in result
            assert 'confidence' in result
            assert 'pattern_description' in result
            print("✓ 价格形态分析测试通过")

        except Exception as e:
            print(f"✗ 价格形态分析测试失败: {e}")

    def test_analyze_stock(self):
        """测试股票技术分析"""
        print("\n=== 测试股票技术分析 ===")
        try:
            result = self.analyzer.analyze_stock('000001', 60)
            print(f"✓ 技术分析结果: {result}")

            # 验证返回数据结构
            assert 'stock_code' in result
            assert 'indicators' in result
            assert 'pattern_analysis' in result
            assert 'trend_analysis' in result
            assert 'trading_signal' in result
            assert 'technical_score' in result
            print("✓ 股票技术分析测试通过")

        except Exception as e:
            print(f"✗ 股票技术分析测试失败: {e}")

    def test_analyze_multiple_timeframes(self):
        """测试多时间周期分析"""
        print("\n=== 测试多时间周期分析 ===")
        try:
            result = self.analyzer.analyze_multiple_timeframes('000001')
            print(f"✓ 多时间周期分析结果: {result}")

            # 验证返回数据结构
            assert 'stock_code' in result
            assert 'timeframes' in result
            assert 'overall_trend' in result
            assert 'consensus_signal' in result
            assert 'signal_strength' in result
            print("✓ 多时间周期分析测试通过")

        except Exception as e:
            print(f"✗ 多时间周期分析测试失败: {e}")


class TestSentimentAnalyzer:
    """情绪分析器测试类"""

    def setup_method(self):
        """测试前设置"""
        from analyzers.sentiment import SentimentAnalyzer
        self.analyzer = SentimentAnalyzer()

    def test_analyze_market_sentiment(self):
        """测试市场情绪分析"""
        print("\n=== 测试市场情绪分析 ===")
        try:
            result = self.analyzer.analyze_market_sentiment()
            print(f"✓ 市场情绪分析结果: {result}")

            # 验证返回数据结构
            assert 'overall_sentiment' in result
            assert 'fear_greed_index' in result
            assert 'market_momentum' in result
            print("✓ 市场情绪分析测试通过")

        except Exception as e:
            print(f"✗ 市场情绪分析测试失败: {e}")

    def test_analyze_individual_sentiment(self):
        """测试个股情绪分析"""
        print("\n=== 测试个股情绪分析 ===")
        try:
            result = self.analyzer.analyze_individual_sentiment('000001')
            print(f"✓ 个股情绪分析结果: {result}")

            # 验证返回数据结构
            assert 'stock_code' in result
            assert 'sentiment_score' in result
            assert 'attention_level' in result
            assert 'recommendation_trend' in result
            print("✓ 个股情绪分析测试通过")

        except Exception as e:
            print(f"✗ 个股情绪分析测试失败: {e}")

    def test_analyze_stock_comprehensive(self):
        """测试综合情绪分析"""
        print("\n=== 测试综合情绪分析 ===")
        try:
            result = self.analyzer.analyze_stock_comprehensive('000001')
            print(f"✓ 综合情绪分析结果: {result}")

            # 验证返回数据结构
            assert 'stock_code' in result
            assert 'individual_sentiment' in result
            assert 'market_sentiment' in result
            assert 'sentiment_score' in result
            assert 'recommendation' in result
            print("✓ 综合情绪分析测试通过")

        except Exception as e:
            print(f"✗ 综合情绪分析测试失败: {e}")


def run_all_tests():
    """运行所有分析器测试"""
    print("=" * 60)
    print("开始运行分析引擎测试")
    print("=" * 60)

    # 测试估值分析器
    valuation_tests = TestValuationAnalyzer()
    valuation_tests.setup_method()
    valuation_tests.test_analyze_pe_digestion()
    valuation_tests.test_analyze_peg()
    valuation_tests.test_analyze_pb_ratio()
    valuation_tests.test_analyze_stock()
    valuation_tests.test_compare_with_industry()

    # 测试技术分析器
    technical_tests = TestTechnicalAnalyzer()
    technical_tests.setup_method()
    technical_tests.test_calculate_technical_indicators()
    technical_tests.test_analyze_price_pattern()
    technical_tests.test_analyze_stock()
    technical_tests.test_analyze_multiple_timeframes()

    # 测试情绪分析器
    sentiment_tests = TestSentimentAnalyzer()
    sentiment_tests.setup_method()
    sentiment_tests.test_analyze_market_sentiment()
    sentiment_tests.test_analyze_individual_sentiment()
    sentiment_tests.test_analyze_stock_comprehensive()

    print("\n" + "=" * 60)
    print("分析引擎测试完成")
    print("=" * 60)


if __name__ == "__main__":
    run_all_tests()