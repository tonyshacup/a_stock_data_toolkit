"""
测试运行器 - IMPLEMENTATION_PLAN.md
运行所有测试并生成测试报告
"""

import sys
import os
import unittest
import json
import time
from pathlib import Path
from datetime import datetime

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


class TestResult:
    """测试结果收集器"""

    def __init__(self):
        self.results = {
            'total_tests': 0,
            'passed_tests': 0,
            'failed_tests': 0,
            'error_tests': 0,
            'test_details': [],
            'start_time': None,
            'end_time': None
        }

    def add_test_result(self, test_name, status, message=""):
        """添加测试结果"""
        self.results['total_tests'] += 1

        test_detail = {
            'test_name': test_name,
            'status': status,
            'message': message,
            'timestamp': datetime.now().isoformat()
        }

        if status == 'PASSED':
            self.results['passed_tests'] += 1
        elif status == 'FAILED':
            self.results['failed_tests'] += 1
        elif status == 'ERROR':
            self.results['error_tests'] += 1

        self.results['test_details'].append(test_detail)

    def get_summary(self):
        """获取测试摘要"""
        total = self.results['total_tests']
        passed = self.results['passed_tests']
        failed = self.results['failed_tests']
        error = self.results['error_tests']

        return {
            'total': total,
            'passed': passed,
            'failed': failed,
            'error': error,
            'pass_rate': round((passed / total * 100) if total > 0 else 0, 2)
        }

    def generate_report(self, output_file=None):
        """生成测试报告"""
        summary = self.get_summary()

        report = {
            'test_report': {
                'generated_at': datetime.now().isoformat(),
                'summary': summary,
                'details': self.results['test_details']
            }
        }

        if output_file:
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(report, f, indent=2, ensure_ascii=False)
            print(f"✓ 测试报告已保存到: {output_file}")

        return report


def run_module_tests(module_name, test_class=None):
    """运行指定模块的测试"""
    print(f"\n{'='*20} {module_name} 测试 {'='*20}")

    try:
        # 动态导入测试模块
        if test_class:
            # 运行特定测试类
            suite = unittest.TestLoader().loadTestsFromTestCase(test_class)
        else:
            # 运行整个模块
            module = __import__(f"tests.{module_name}", fromlist=[module_name])
            suite = unittest.TestLoader().loadTestsFromModule(module)

        # 运行测试
        runner = unittest.TextTestRunner(verbosity=2)
        result = runner.run(suite)

        return result

    except Exception as e:
        print(f"✗ 运行 {module_name} 测试时出错: {e}")
        return None


def run_performance_tests():
    """运行性能测试"""
    print(f"\n{'='*20} 性能测试 {'='*20}")

    performance_results = {}

    # 测试数据加载性能
    try:
        start_time = time.time()

        # 模拟数据加载
        from core.config import config
        data_dir = config.get('data_dir')

        end_time = time.time()
        loading_time = end_time - start_time

        performance_results['data_loading'] = {
            'time_seconds': round(loading_time, 4),
            'status': 'PASSED' if loading_time < 1.0 else 'SLOW'
        }
        print(f"✓ 数据加载时间: {loading_time:.4f}秒")

    except Exception as e:
        performance_results['data_loading'] = {
            'time_seconds': 0,
            'status': 'ERROR',
            'error': str(e)
        }
        print(f"✗ 数据加载性能测试失败: {e}")

    # 测试API响应性能
    try:
        from fastapi.testclient import TestClient
        from api.v1.main import app
        client = TestClient(app)

        start_time = time.time()
        response = client.get("/api/v1/health")
        end_time = time.time()

        api_time = end_time - start_time

        performance_results['api_response'] = {
            'time_seconds': round(api_time, 4),
            'status': 'PASSED' if api_time < 0.1 else 'SLOW',
            'status_code': response.status_code
        }
        print(f"✓ API响应时间: {api_time:.4f}秒")

    except Exception as e:
        performance_results['api_response'] = {
            'time_seconds': 0,
            'status': 'ERROR',
            'error': str(e)
        }
        print(f"✗ API响应性能测试失败: {e}")

    return performance_results


def run_coverage_check():
    """检查测试覆盖率"""
    print(f"\n{'='*20} 测试覆盖率检查 {'='*20}")

    # 获取所有测试文件
    test_dir = Path(__file__).parent
    test_files = list(test_dir.glob("test_*.py"))

    # 获取所有源文件
    source_files = []
    for root, dirs, files in os.walk(project_root):
        # 跳过测试目录和__pycache__
        if 'tests' in root or '__pycache__' in root:
            continue

        for file in files:
            if file.endswith('.py') and not file.startswith('test_'):
                source_files.append(Path(root) / file)

    coverage_info = {
        'test_files': len(test_files),
        'source_files': len(source_files),
        'coverage': {}
    }

    # 简单的覆盖率检查（实际项目中应使用coverage.py）
    for source_file in source_files[:5]:  # 检查前5个文件作为示例
        rel_path = source_file.relative_to(project_root)
        test_exists = any(f"test_{rel_path.stem}" in str(test_file) for test_file in test_files)

        coverage_info['coverage'][str(rel_path)] = {
            'has_test': test_exists,
            'test_file': None
        }

        if test_exists:
            # 查找对应的测试文件
            for test_file in test_files:
                if f"test_{rel_path.stem}" in str(test_file):
                    coverage_info['coverage'][str(rel_path)]['test_file'] = str(test_file.relative_to(test_dir))
                    break

    print(f"✓ 测试文件数: {coverage_info['test_files']}")
    print(f"✓ 源文件数: {coverage_info['source_files']}")
    print("✓ 源文件测试覆盖情况:")

    covered_files = 0
    for source, info in coverage_info['coverage'].items():
        status = "✓" if info['has_test'] else "✗"
        print(f"  {status} {source}")
        if info['has_test']:
            covered_files += 1

    coverage_rate = round((covered_files / len(coverage_info['coverage'])) * 100, 2) if coverage_info['coverage'] else 0
    print(f"\n✓ 测试覆盖率: {coverage_rate}%")

    return coverage_info


def main():
    """主函数 - 运行所有测试"""
    print("=" * 60)
    print("A股数据工具包 - 完整测试套件")
    print("=" * 60)

    # 初始化测试结果
    test_result = TestResult()
    test_result.results['start_time'] = datetime.now()

    # 运行各模块测试
    test_modules = [
        ('test_core', None),
        ('test_analyzers', None),
        ('test_websocket', None)
    ]

    all_passed = True

    for module_name, test_class in test_modules:
        print(f"\n正在运行 {module_name}...")

        try:
            if test_class:
                # 从模块导入测试类
                module = __import__(f"tests.{module_name}", fromlist=[test_class.__name__])
                test_instance = getattr(module, test_class.__name__)()
                test_instance.setup_method()

                # 运行所有测试方法
                for method in dir(test_instance):
                    if method.startswith('test_'):
                        try:
                            print(f"  运行 {method}...")
                            getattr(test_instance, method)()
                            test_result.add_test_result(f"{module_name}.{method}", 'PASSED')
                        except Exception as e:
                            test_result.add_test_result(f"{module_name}.{method}", 'FAILED', str(e))
                            all_passed = False
            else:
                # 运行整个模块
                result = run_module_tests(module_name)
                if result and result.wasSuccessful():
                    test_result.add_test_result(f"{module_name}", 'PASSED')
                else:
                    test_result.add_test_result(f"{module_name}", 'FAILED')
                    all_passed = False

        except Exception as e:
            test_result.add_test_result(f"{module_name}", 'ERROR', str(e))
            all_passed = False

    # 运行性能测试
    performance_results = run_performance_tests()
    for test_name, result in performance_results.items():
        status = result.get('status', 'ERROR')
        message = result.get('error', '') or f"时间: {result.get('time_seconds', 0)}秒"
        test_result.add_test_result(f"performance.{test_name}", status, message)

    # 运行覆盖率检查
    coverage_info = run_coverage_check()
    test_result.add_test_result('coverage', 'PASSED', f"覆盖率: {round((len([c for c in coverage_info['coverage'].values() if c['has_test']]) / len(coverage_info['coverage'])) * 100, 2)}%")

    # 记录结束时间
    test_result.results['end_time'] = datetime.now()

    # 生成报告
    report = test_result.generate_report('test_report.json')

    # 打印摘要
    print("\n" + "=" * 60)
    print("测试完成 - 摘要")
    print("=" * 60)

    summary = test_result.get_summary()
    print(f"总测试数: {summary['total']}")
    print(f"通过数: {summary['passed']} ✓")
    print(f"失败数: {summary['failed']} ✗")
    print(f"错误数: {summary['error']} ⚠️")
    print(f"通过率: {summary['pass_rate']}%")

    if all_passed and summary['pass_rate'] == 100:
        print("\n🎉 所有测试通过！")
        return 0
    else:
        print("\n❌ 部分测试失败，请检查详细报告。")
        return 1


if __name__ == "__main__":
    sys.exit(main())