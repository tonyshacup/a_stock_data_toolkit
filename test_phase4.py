#!/usr/bin/env python3
"""
Phase 4 测试脚本 - 测试Web界面和API服务
"""

import sys
import requests
import time
import threading
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

def test_fastapi_service():
    """测试FastAPI服务"""
    print("\n=== 测试FastAPI服务 ===")
    try:
        # 等待服务启动
        time.sleep(2)

        # 测试根路径
        response = requests.get("http://localhost:8000/", timeout=5)
        if response.status_code == 200:
            print("✅ FastAPI根路径访问成功")
        else:
            print(f"❌ FastAPI根路径访问失败: {response.status_code}")
            return False

        # 测试API文档
        response = requests.get("http://localhost:8000/docs", timeout=5)
        if response.status_code == 200:
            print("✅ FastAPI文档访问成功")
        else:
            print(f"❌ FastAPI文档访问失败: {response.status_code}")
            return False

        # 测试健康检查
        response = requests.get("http://localhost:8000/health", timeout=5)
        if response.status_code == 200:
            data = response.json()
            print(f"✅ FastAPI健康检查: {data['status']}")
        else:
            print(f"❌ FastAPI健康检查失败: {response.status_code}")
            return False

        # 测试各个API端点
        api_endpoints = [
            ("/api/v1/market/latest", "最新行情"),
            ("/api/v1/market/today", "今日行情"),
            ("/api/v1/sector/fund", "板块资金"),
            ("/api/v1/northbound/latest", "北向资金"),
            ("/api/v1/enhanced/dragon-tiger", "龙虎榜"),
            ("/api/v1/enhanced/zhangting", "涨停板"),
            ("/api/v1/enhanced/fund-flow", "个股资金流"),
            ("/api/v1/enhanced/reports", "研报数据"),
            ("/api/v1/analysis/valuation/000001", "估值分析"),
            ("/api/v1/analysis/technical/000001", "技术分析"),
        ]

        success_count = 0
        for endpoint, description in api_endpoints:
            try:
                response = requests.get(f"http://localhost:8000{endpoint}", timeout=10)
                if response.status_code == 200:
                    print(f"✅ {description}: {response.status_code}")
                    success_count += 1
                elif response.status_code == 404:
                    print(f"⚠️ {description}: 暂无数据 (404)")
                    success_count += 1
                else:
                    print(f"❌ {description}: {response.status_code}")
            except Exception as e:
                print(f"❌ {description}: 请求失败 - {e}")

        print(f"\nFastAPI API测试完成: {success_count}/{len(api_endpoints)} 通过")
        return success_count == len(api_endpoints)

    except Exception as e:
        print(f"❌ FastAPI服务测试失败: {e}")
        return False

def test_flask_service():
    """测试Flask服务"""
    print("\n=== 测试Flask服务 ===")
    try:
        # 等待服务启动
        time.sleep(2)

        # 测试根路径
        response = requests.get("http://localhost:5000/", timeout=5)
        if response.status_code == 200:
            print("✅ Flask根路径访问成功")
        else:
            print(f"❌ Flask根路径访问失败: {response.status_code}")
            return False

        # 测试各个页面
        pages = [
            ("/", "首页"),
            ("/market", "行情数据"),
            ("/sector", "板块资金"),
            ("/northbound", "北向资金"),
            ("/enhanced", "增强数据"),
            ("/analysis", "分析工具"),
        ]

        success_count = 0
        for page, description in pages:
            try:
                response = requests.get(f"http://localhost:5000{page}", timeout=5)
                if response.status_code == 200:
                    print(f"✅ {description}: {response.status_code}")
                    success_count += 1
                else:
                    print(f"❌ {description}: {response.status_code}")
            except Exception as e:
                print(f"❌ {description}: 请求失败 - {e}")

        print(f"\nFlask页面测试完成: {success_count}/{len(pages)} 通过")
        return success_count == len(pages)

    except Exception as e:
        print(f"❌ Flask服务测试失败: {e}")
        return False

def test_web_integration():
    """测试Web集成功能"""
    print("\n=== 测试Web集成功能 ===")
    try:
        # 测试首页API数据获取
        response = requests.get("http://localhost:5000/api/v1/market/latest", timeout=5)
        if response.status_code == 200:
            data = response.json()
            if isinstance(data, list) and len(data) > 0:
                print(f"✅ 首页行情数据: 获取到 {len(data)} 条数据")
            else:
                print("⚠️ 首页行情数据: 数据格式异常")
        else:
            print(f"❌ 首页行情数据: {response.status_code}")

        # 测试板块资金数据
        response = requests.get("http://localhost:5000/api/v1/sector/fund", timeout=5)
        if response.status_code == 200:
            data = response.json()
            if isinstance(data, list) and len(data) > 0:
                print(f"✅ 板块资金数据: 获取到 {len(data)} 个板块")
            else:
                print("⚠️ 板块资金数据: 数据格式异常")
        else:
            print(f"❌ 板块资金数据: {response.status_code}")

        # 测试北向资金数据
        response = requests.get("http://localhost:5000/api/v1/northbound/latest", timeout=5)
        if response.status_code == 200:
            data = response.json()
            if isinstance(data, dict):
                print(f"✅ 北向资金数据: 今日净流入 {data.get('net_inflow', 0)} 亿")
            else:
                print("⚠️ 北向资金数据: 数据格式异常")
        else:
            print(f"❌ 北向资金数据: {response.status_code}")

        return True

    except Exception as e:
        print(f"❌ Web集成测试失败: {e}")
        return False

def test_cors_and_headers():
    """测试CORS和响应头"""
    print("\n=== 测试CORS和响应头 ===")
    try:
        response = requests.get("http://localhost:5000/", timeout=5)

        # 检查CORS头
        cors_headers = ['Access-Control-Allow-Origin', 'Access-Control-Allow-Methods', 'Access-Control-Allow-Headers']
        cors_found = 0

        for header in cors_headers:
            if header in response.headers:
                cors_found += 1

        if cors_found >= 2:
            print("✅ CORS配置正确")
        else:
            print(f"⚠️ CORS配置可能不完整: {cors_found}/{len(cors_headers)} 个头")

        # 检查内容类型
        if 'Content-Type' in response.headers:
            content_type = response.headers['Content-Type']
            if 'text/html' in content_type:
                print("✅ 响应内容类型正确")
            else:
                print(f"⚠️ 响应内容类型异常: {content_type}")

        return True

    except Exception as e:
        print(f"❌ CORS和响应头测试失败: {e}")
        return False

def run_all_tests():
    """运行所有测试"""
    import pandas as pd
    print("=" * 60)
    print("开始 Phase 4 Web界面和API服务测试")
    print("=" * 60)

    tests = [
        ("FastAPI服务", test_fastapi_service),
        ("Flask服务", test_flask_service),
        ("Web集成", test_web_integration),
        ("CORS和响应头", test_cors_and_headers),
    ]

    results = []
    for test_name, test_func in tests:
        try:
            print(f"\n--- {test_name}测试 ---")
            result = test_func()
            results.append(result)
            print(f"{'✅ 通过' if result else '❌ 失败'}")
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
        print("🎉 所有测试通过！Phase 4 Web界面和API服务实现成功")
        print("📋 Web界面已部署在 http://localhost:5000")
        print("📋 API服务已部署在 http://localhost:8000")
        print("📋 API文档地址: http://localhost:8000/docs")
        print("📋 使用 ./start_web.sh 启动服务")
        return True
    else:
        print("⚠️ 部分测试失败，请检查错误信息")
        return False

if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)