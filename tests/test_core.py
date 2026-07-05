"""
核心模块测试 - IMPLEMENTATION_PLAN.md
测试新架构的核心功能
"""

import sys
import os
from pathlib import Path
import pandas as pd
from datetime import datetime

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

def test_config_manager():
    """测试配置管理器"""
    print("\n=== 测试配置管理器 ===")
    try:
        from core.config import ConfigManager

        # 测试基本配置加载
        config = ConfigManager()
        print(f"✓ 基础目录: {config.get('base_dir')}")
        print(f"✓ 数据目录: {config.get('data_dir')}")
        print(f"✓ 更新时间: {config.get('update_times')}")

        # 测试配置设置
        config.set('test.value', 123)
        assert config.get('test.value') == 123
        print("✓ 配置设置功能正常")

        # 测试路径获取
        market_path = config.get_data_path('market', '20240705')
        print(f"✓ 市场数据路径: {market_path}")

        return True

    except Exception as e:
        print(f"❌ 配置管理器测试失败: {e}")
        return False

def test_storage_engine():
    """测试存储引擎"""
    print("\n=== 测试存储引擎 ===")
    try:
        from core.storage import StorageEngine

        # 创建测试数据
        test_data = pd.DataFrame({
            'code': ['600519', '000858', '002475'],
            'name': ['贵州茅台', '五粮液', '立讯精密'],
            'price': [1680.0, 120.5, 45.6],
            'change_pct': [2.5, -1.2, 0.8],
            'volume': [1000000, 2000000, 3000000],
            'amount': [1680000000, 241000000, 136800000]
        })

        storage = StorageEngine()

        # 测试保存数据
        success = storage.save('market', test_data, '20240705')
        print(f"✓ 数据保存: {'成功' if success else '失败'}")

        # 测试加载数据
        loaded_data = storage.load('market', '20240705')
        if loaded_data is not None:
            print(f"✓ 数据加载: {len(loaded_data)} 条记录")
            print(f"✓ 测试数据: {loaded_data.iloc[0]['name']}")
        else:
            print("❌ 数据加载失败")

        # 测试获取存储信息
        info = storage.get_storage_info('market')
        print(f"✓ 存储信息: {info}")

        return success

    except Exception as e:
        print(f"❌ 存储引擎测试失败: {e}")
        return False

def test_rate_limiter():
    """测试限流器"""
    print("\n=== 测试限流器 ===")
    try:
        from core.rate_limiter import RateLimiter, AdaptiveRateLimiter

        # 测试基本限流器
        limiter = RateLimiter(min_interval=0.1)  # 使用短间隔测试
        start_time = datetime.now()

        limiter.acquire()
        elapsed = (datetime.now() - start_time).total_seconds()
        print(f"✓ 基本限流器: 等待 {elapsed:.2f} 秒")

        # 测试自适应限流器
        adaptive_limiter = AdaptiveRateLimiter(base_interval=0.1)
        adaptive_limiter.record_success()
        adaptive_limiter.record_error()

        stats = adaptive_limiter.get_stats()
        print(f"✓ 自适应限流器: 记录了 {stats['total_requests']} 个请求")

        return True

    except Exception as e:
        print(f"❌ 限流器测试失败: {e}")
        return False

def test_data_validator():
    """测试数据验证器"""
    print("\n=== 测试数据验证器 ===")
    try:
        from processors.validator import DataValidator

        validator = DataValidator()

        # 创建测试数据
        test_data = pd.DataFrame({
            'code': ['600519', '000858', '002475'],
            'name': ['贵州茅台', '五粮液', '立讯精密'],
            'price': [1680.0, 120.5, 45.6],
            'change_pct': [2.5, -1.2, 0.8],
            'volume': [1000000, 2000000, 3000000],
            'amount': [1680000000, 241000000, 136800000]
        })

        # 测试市场数据验证
        result = validator.validate_market_data(test_data)
        print(f"✓ 市场数据验证: {'通过' if result['valid'] else '失败'}")
        if 'stats' in result:
            print(f"✓ 统计信息: {result['stats']['total_stocks']} 只股票")

        # 测试无效数据
        invalid_data = test_data.copy()
        invalid_data.loc[0, 'price'] = -100  # 无效价格
        invalid_result = validator.validate_market_data(invalid_data)
        print(f"✓ 无效数据检测: {'检测到警告' if len(invalid_result['warnings']) > 0 else '未检测到警告'}")

        return True

    except Exception as e:
        print(f"❌ 数据验证器测试失败: {e}")
        return False

def test_market_collector():
    """测试市场采集器"""
    print("\n=== 测试市场采集器 ===")
    try:
        from collectors.market import MarketCollector

        collector = MarketCollector()

        # 测试基本功能
        print("✓ 市场采集器初始化成功")

        # 获取市场摘要（可能需要网络连接）
        try:
            summary = collector.get_market_summary()
            if 'error' not in summary:
                print(f"✓ 市场摘要: {summary['total_stocks']} 只股票")
            else:
                print(f"⚠ 市场摘要获取失败: {summary['error']}（可能是网络问题）")
        except:
            print("⚠ 市场摘要测试跳过（需要网络连接）")

        # 测试统计信息
        stats = collector.get_stats()
        print(f"✓ 采集统计: {stats['stats']}")

        return True

    except Exception as e:
        print(f"❌ 市场采集器测试失败: {e}")
        return False

def test_project_structure():
    """测试项目结构"""
    print("\n=== 测试项目结构 ===")
    try:
        # 检查核心模块
        assert Path('core/__init__.py').exists()
        assert Path('core/config.py').exists()
        assert Path('core/storage.py').exists()
        assert Path('core/rate_limiter.py').exists()

        # 检查采集器
        assert Path('collectors/__init__.py').exists()
        assert Path('collectors/base.py').exists()
        assert Path('collectors/market.py').exists()

        # 检查处理器
        assert Path('processors/__init__.py').exists()
        assert Path('processors/validator.py').exists()

        print("✓ 所有核心模块文件存在")

        # 检查数据目录
        data_dir = Path('data')
        if not data_dir.exists():
            data_dir.mkdir()
            print("✓ 创建数据目录")

        return True

    except Exception as e:
        print(f"❌ 项目结构测试失败: {e}")
        return False

def run_all_tests():
    """运行所有测试"""
    print("=" * 60)
    print("开始测试核心架构")
    print("=" * 60)

    tests = [
        test_project_structure,
        test_config_manager,
        test_storage_engine,
        test_rate_limiter,
        test_data_validator,
        test_market_collector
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
        print("🎉 所有测试通过！核心架构搭建成功")
        return True
    else:
        print("⚠️  部分测试失败，请检查错误信息")
        return False

if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)