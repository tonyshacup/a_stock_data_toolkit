"""
存储引擎 - IMPLEMENTATION_PLAN.md
统一的数据存储接口，支持Parquet格式和高效查询
"""

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from pathlib import Path
from typing import Optional, Dict, Any, List, Union
from datetime import datetime, timedelta
import logging
import json
import os
from concurrent.futures import ThreadPoolExecutor

from .config import config

logger = logging.getLogger(__name__)

class StorageEngine:
    """统一存储引擎"""

    def __init__(self):
        self.data_dir = config.data_dir
        self.compression = 'snappy'  # 使用Snappy压缩

    def save_market_data(self, data: pd.DataFrame, date: str) -> bool:
        """保存市场行情数据"""
        return self.save('market', data, date, partition_by='date')

    def save_sector_data(self, data: pd.DataFrame, date: str) -> bool:
        """保存板块资金流数据"""
        return self.save('sector_fund', data, date, partition_by='date')

    def save_northbound_data(self, data: pd.DataFrame, date: str) -> bool:
        """保存北向资金数据"""
        return self.save('northbound', data, date, partition_by='date')

    def save_financials_data(self, data: pd.DataFrame, date: str) -> bool:
        """保存财报数据"""
        return self.save('financials', data, date, partition_by='report_date')

    def save_enhanced_data(self, data: pd.DataFrame, data_type: str, date: str) -> bool:
        """保存增强数据"""
        return self.save(f'enhanced/{data_type}', data, date)

    def save(self, data_type: str, data: pd.DataFrame, date: str,
             partition_by: Optional[str] = None, metadata: Optional[Dict] = None) -> bool:
        """
        保存数据到Parquet文件

        Args:
            data_type: 数据类型
            data: DataFrame数据
            date: 日期
            partition_by: 分区字段
            metadata: 元数据

        Returns:
            bool: 是否保存成功
        """
        try:
            if data is None or data.empty:
                logger.warning(f"数据为空，跳过保存: {data_type}_{date}")
                return False

            # 确保数据目录存在
            type_dir = self.data_dir / data_type
            type_dir.mkdir(parents=True, exist_ok=True)

            # 如果有分区字段，按分区保存
            if partition_by and partition_by in data.columns:
                return self._save_partitioned(data, type_dir, date, partition_by)
            else:
                return self._save_single_file(data, type_dir, date, metadata)

        except Exception as e:
            logger.error(f"保存数据失败 {data_type}_{date}: {e}")
            return False

    def _save_partitioned(self, data: pd.DataFrame, type_dir: Path,
                          date: str, partition_by: str) -> bool:
        """按分区保存"""
        try:
            # 按分区字段分组
            grouped = data.groupby(partition_by)

            # 并行保存
            with ThreadPoolExecutor(max_workers=4) as executor:
                futures = []
                for partition_value, group_data in grouped:
                    partition_dir = type_dir / str(partition_value)
                    partition_dir.mkdir(parents=True, exist_ok=True)

                    file_name = f"{type_dir.name}_{date}.parquet"
                    file_path = partition_dir / file_name

                    future = executor.submit(
                        self._write_parquet,
                        group_data,
                        file_path
                    )
                    futures.append(future)

                # 等待所有保存完成
                success_count = sum(1 for f in futures if f.result())
                return success_count == len(futures)

        except Exception as e:
            logger.error(f"分区保存失败: {e}")
            return False

    def _save_single_file(self, data: pd.DataFrame, type_dir: Path,
                         date: str, metadata: Optional[Dict] = None) -> bool:
        """保存单个文件"""
        try:
            file_name = f"{type_dir.name}_{date}.parquet"
            file_path = type_dir / file_name

            # 添加元数据
            if metadata:
                table = pa.Table.from_pandas(data)
                # PyArrow元数据支持有限，这里用注释代替
                pass

            # 写入Parquet文件
            self._write_parquet(data, file_path)

            logger.info(f"数据保存成功: {file_path}")
            return True

        except Exception as e:
            logger.error(f"单文件保存失败: {e}")
            return False

    def _write_parquet(self, data: pd.DataFrame, file_path: Path):
        """写入Parquet文件"""
        # 转换为Arrow Table
        table = pa.Table.from_pandas(data)

        # 写入文件
        pq.write_table(
            table,
            file_path,
            compression=self.compression,
            write_statistics=True
        )

    def load(self, data_type: str, date: str,
             filters: Optional[List] = None) -> Optional[pd.DataFrame]:
        """
        加载数据

        Args:
            data_type: 数据类型
            date: 日期
            filters: 过滤条件

        Returns:
            DataFrame: 加载的数据
        """
        try:
            # 尝试加载最新文件
            file_path = self.data_dir / data_type / f"{data_type}_{date}.parquet"
            if not file_path.exists():
                # 尝试查找其他日期格式
                pattern = self.data_dir / data_type / f"{data_type}*.parquet"
                matching_files = list(pattern.parent.glob(f"{pattern.name}"))
                if not matching_files:
                    return None

                # 选择最新的文件
                matching_files.sort(key=lambda x: x.stat().st_mtime, reverse=True)
                file_path = matching_files[0]

            # 读取Parquet文件
            table = pq.read_table(file_path, filters=filters)
            df = table.to_pandas()

            logger.info(f"数据加载成功: {file_path}")
            return df

        except Exception as e:
            logger.error(f"数据加载失败 {data_type}_{date}: {e}")
            return None

    def load_latest(self, data_type: str, n: int = 1) -> List[pd.DataFrame]:
        """加载最新的n条数据"""
        try:
            type_dir = self.data_dir / data_type
            if not type_dir.exists():
                return []

            # 查找所有Parquet文件
            parquet_files = list(type_dir.glob("*.parquet"))
            if not parquet_files:
                return []

            # 按修改时间排序
            parquet_files.sort(key=lambda x: x.stat().st_mtime, reverse=True)

            # 加载最新的n个文件
            dataframes = []
            for file_path in parquet_files[:n]:
                table = pq.read_table(file_path)
                df = table.to_pandas()
                dataframes.append(df)

            return dataframes

        except Exception as e:
            logger.error(f"加载最新数据失败: {e}")
            return []

    def cleanup_old_data(self, data_type: str, days: int = 90):
        """清理旧数据"""
        try:
            type_dir = self.data_dir / data_type
            if not type_dir.exists():
                return

            cutoff_date = datetime.now() - timedelta(days=days)
            cleaned_count = 0

            for file_path in type_dir.glob("*.parquet"):
                file_mtime = datetime.fromtimestamp(file_path.stat().st_mtime)
                if file_mtime < cutoff_date:
                    file_path.unlink()
                    cleaned_count += 1
                    logger.info(f"已删除旧文件: {file_path}")

            if cleaned_count > 0:
                logger.info(f"清理完成: {data_type} 删除了 {cleaned_count} 个文件")

        except Exception as e:
            logger.error(f"清理旧数据失败: {e}")

    def get_storage_info(self, data_type: str) -> Dict[str, Any]:
        """获取存储信息"""
        try:
            type_dir = self.data_dir / data_type
            if not type_dir.exists():
                return {"exists": False}

            files = list(type_dir.glob("*.parquet"))
            total_size = sum(f.stat().st_size for f in files)

            # 获取日期范围
            dates = []
            for f in files:
                name = f.stem
                parts = name.split('_')
                if len(parts) >= 2:
                    dates.append(parts[1])

            return {
                "exists": True,
                "file_count": len(files),
                "total_size_mb": total_size / (1024 * 1024),
                "earliest_date": min(dates) if dates else None,
                "latest_date": max(dates) if dates else None
            }

        except Exception as e:
            logger.error(f"获取存储信息失败: {e}")
            return {"exists": False, "error": str(e)}

    def list_available_dates(self, data_type: str) -> List[str]:
        """列出可用的日期"""
        try:
            type_dir = self.data_dir / data_type
            if not type_dir.exists():
                return []

            dates = set()
            for file_path in type_dir.glob("*.parquet"):
                name = file_path.stem
                parts = name.split('_')
                if len(parts) >= 2:
                    dates.add(parts[1])

            return sorted(list(dates))

        except Exception as e:
            logger.error(f"列出可用日期失败: {e}")
            return []

    def backup_data(self, data_type: str, backup_dir: Optional[Path] = None) -> bool:
        """备份数据"""
        try:
            if backup_dir is None:
                backup_dir = self.data_dir / "backup"

            type_dir = self.data_dir / data_type
            if not type_dir.exists():
                return True

            backup_type_dir = backup_dir / data_type
            backup_type_dir.mkdir(parents=True, exist_ok=True)

            # 复制所有文件
            import shutil
            for file_path in type_dir.glob("*.parquet"):
                shutil.copy2(file_path, backup_type_dir)

            logger.info(f"数据备份完成: {data_type} -> {backup_type_dir}")
            return True

        except Exception as e:
            logger.error(f"数据备份失败: {e}")
            return False

# 全局存储引擎实例
storage = StorageEngine()

# 便捷函数
def get_storage() -> StorageEngine:
    """获取存储引擎实例"""
    return storage