#!/usr/bin/env python3
"""
A股数据更新工具 - 定时任务脚本

使用方法:
    python schedule_update.py    # 运行一次
    python schedule_update.py --auto    # 自动模式（根据时间判断）
"""

import subprocess
import sys
from datetime import datetime, time
from config import UPDATE_TIMES
from pathlib import Path


def should_update(name: str, current_time: time) -> bool:
    """判断是否应该更新"""
    target_time_str = UPDATE_TIMES.get(name)
    if not target_time_str:
        return True

    target_time = datetime.strptime(target_time_str, "%H:%M").time()

    # 如果当前时间在目标时间之后，且还没运行过，则更新
    return current_time >= target_time


def run_update(type_name: str, args: list = None) -> dict:
    """运行更新"""
    cmd = [sys.executable, "updater.py", "--type", type_name]
    if args:
        cmd.extend(args)

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return {"success": True, "output": result.stdout}
    except subprocess.CalledProcessError as e:
        return {"success": False, "output": e.stderr}


def main():
    """主函数"""
    import argparse

    parser = argparse.ArgumentParser(description="A股数据定时更新")
    parser.add_argument("--auto", action="store_true", help="自动模式")
    parser.add_argument("--force", action="store_true", help="强制更新所有")

    args = parser.parse_args()

    now = datetime.now()
    current_time = now.time()

    print(f"当前时间: {now.strftime('%Y-%m-%d %H:%M:%S')}")

    if args.force:
        print("强制更新所有数据...")
        result = run_update("all")
        print(result['output'])
        return

    if args.auto:
        # 自动模式：根据时间判断
        tasks = []

        # 判断各项更新
        for name, target_time in UPDATE_TIMES.items():
            target = datetime.strptime(target_time, "%H:%M").time()
            if current_time >= target:
                # 检查今日是否已更新（简单逻辑：查看今日文件）
                from storage import get_market_storage
                storage = get_market_storage()
                latest = storage.get_latest_file(name.replace("_fund", "_quotes").replace("_northbound", "_northbound"))
                if latest and "today" in storage.__class__.__name__:
                    print(f"[SKIP] {name}: 今日已更新")
                    continue

                tasks.append(name)

        if tasks:
            print(f"待更新任务: {tasks}")
            for task in tasks:
                print(f"\n更新 {task}...")
                result = run_update(task)
                print(result['output'])
        else:
            print("当前时间无需更新任何任务")
            print(f"更新时间配置: {UPDATE_TIMES}")
    else:
        # 手动模式：更新所有
        print("更新所有数据...")
        result = run_update("all")
        print(result['output'])


if __name__ == "__main__":
    main()