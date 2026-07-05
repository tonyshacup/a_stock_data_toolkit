"""
数据存储模块 - 处理去重和保存
"""

import json
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Dict, Any
import logging

from config import (
    DATA_DIR, MARKET_DIR, SECTOR_DIR, NORTHBOUND_DIR, FINANCIALS_DIR,
    RETENTION_DAYS, MAX_DAILY_FILES, LOGS_DIR
)

# 配置日志
LOGS_DIR.mkdir(parents=True, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOGS_DIR / "data_update.log", encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class DataStorage:
    """数据存储基类"""

    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def get_today_filename(self, prefix: str, ext: str = "parquet") -> Path:
        """获取今日数据文件名"""
        date_str = datetime.now().strftime('%Y%m%d')
        return self.data_dir / f"{prefix}_{date_str}.{ext}"

    def get_latest_file(self, prefix: str, ext: str = "parquet") -> Optional[Path]:
        """获取最新的数据文件"""
        pattern = f"{prefix}_*.{ext}"
        files = sorted(self.data_dir.glob(pattern), reverse=True)
        return files[0] if files else None

    def save_parquet(self, df: pd.DataFrame, filename: Path) -> bool:
        """保存为 parquet 格式"""
        if df.empty:
            logger.warning(f"数据为空，跳过保存: {filename}")
            return False
        try:
            df.to_parquet(filename, engine='pyarrow')
            logger.info(f"已保存: {filename} ({len(df)} 行)")
            return True
        except Exception as e:
            logger.error(f"保存失败 {filename}: {e}")
            return False

    def load_parquet(self, filename: Path) -> pd.DataFrame:
        """加载 parquet 文件"""
        if not filename.exists():
            return pd.DataFrame()
        try:
            return pd.read_parquet(filename)
        except Exception as e:
            logger.error(f"加载失败 {filename}: {e}")
            return pd.DataFrame()

    def save_json(self, data: Any, filename: Path) -> bool:
        """保存为 JSON 格式"""
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2, default=str)
            logger.info(f"已保存: {filename}")
            return True
        except Exception as e:
            logger.error(f"保存失败 {filename}: {e}")
            return False

    def load_json(self, filename: Path) -> Any:
        """加载 JSON 文件"""
        if not filename.exists():
            return None
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"加载失败 {filename}: {e}")
            return None

    def clean_old_files(self, prefix: str, ext: str = "parquet", keep_days: int = RETENTION_DAYS):
        """清理旧文件"""
        pattern = f"{prefix}_*.{ext}"
        files = sorted(self.data_dir.glob(pattern), reverse=True)

        cutoff_date = datetime.now() - timedelta(days=keep_days)
        deleted = 0

        for f in files[MAX_DAILY_FILES:]:
            # 尝试解析日期
            try:
                date_str = f.stem.split('_')[-1]
                file_date = datetime.strptime(date_str, '%Y%m%d')
                if file_date < cutoff_date:
                    f.unlink()
                    deleted += 1
                    logger.info(f"已删除旧文件: {f.name}")
            except Exception as e:
                # 无法解析日期，跳过
                continue

        if deleted > 0:
            logger.info(f"清理完成，共删除 {deleted} 个旧文件")


class MarketStorage(DataStorage):
    """全市场行情存储"""

    def save_market_quotes(self, df: pd.DataFrame) -> bool:
        """保存全市场行情"""
        filename = self.get_today_filename("market_quotes")
        return self.save_parquet(df, filename)

    def load_latest_market_quotes(self) -> pd.DataFrame:
        """加载最新行情"""
        filename = self.get_latest_file("market_quotes")
        return self.load_parquet(filename)

    def deduplicate_and_save(self, df: pd.DataFrame) -> tuple[bool, str]:
        """去重并保存（基于 code + date）"""
        if df.empty:
            return False, "数据为空"

        # 加载历史数据
        latest = self.load_latest_market_quotes()

        if not latest.empty and 'date' in latest.columns:
            latest_date = latest['date'].iloc[0]
            current_date = df['date'].iloc[0] if 'date' in df.columns else datetime.now().strftime('%Y-%m-%d')

            if latest_date == current_date:
                # 同一天的数据，直接覆盖
                return self.save_market_quotes(df), "已更新今日数据"
            else:
                # 不同日期，新建文件
                return self.save_market_quotes(df), f"新建数据文件 (上次: {latest_date})"

        return self.save_market_quotes(df), "首次保存数据"

    def clean_old(self):
        """清理旧行情数据"""
        self.clean_old_files("market_quotes")


class SectorFundStorage(DataStorage):
    """板块资金流存储"""

    def save_sector_fund(self, df: pd.DataFrame) -> bool:
        """保存板块资金流"""
        filename = self.get_today_filename("sector_fund")
        return self.save_parquet(df, filename)

    def load_latest_sector_fund(self) -> pd.DataFrame:
        """加载最新板块资金流"""
        filename = self.get_latest_file("sector_fund")
        return self.load_parquet(filename)

    def deduplicate_and_save(self, df: pd.DataFrame) -> tuple[bool, str]:
        """去重并保存"""
        if df.empty:
            return False, "数据为空"

        latest = self.load_latest_sector_fund()

        if not latest.empty and 'date' in latest.columns:
            latest_date = latest['date'].iloc[0]
            current_date = df['date'].iloc[0] if 'date' in df.columns else datetime.now().strftime('%Y-%m-%d')

            if latest_date == current_date:
                return self.save_sector_fund(df), "已更新今日数据"
            else:
                return self.save_sector_fund(df), f"新建数据文件 (上次: {latest_date})"

        return self.save_sector_fund(df), "首次保存数据"

    def clean_old(self):
        """清理旧数据"""
        self.clean_old_files("sector_fund")


class NorthboundStorage(DataStorage):
    """北向资金存储"""

    def save_northbound(self, data: Dict) -> bool:
        """保存北向资金数据（JSON格式）"""
        filename = self.get_today_filename("northbound", ext="json")

        # 保存详细历史
        if 'history' in data and isinstance(data['history'], pd.DataFrame):
            history_file = self.data_dir / "northbound_history.csv"
            data['history'].to_csv(history_file, index=False)
            logger.info(f"已保存历史数据: {history_file}")

        # 保存当日快照
        snapshot = {
            'date': data.get('date'),
            'hgt_yi': data.get('hgt_yi'),
            'sgt_yi': data.get('sgt_yi'),
            'total_yi': data.get('total_yi'),
            'update_time': datetime.now().isoformat()
        }
        return self.save_json(snapshot, filename)

    def load_latest_northbound(self) -> Optional[Dict]:
        """加载最新北向资金快照"""
        filename = self.get_latest_file("northbound", ext="json")
        return self.load_json(filename)

    def load_northbound_history(self) -> pd.DataFrame:
        """加载北向资金历史"""
        history_file = self.data_dir / "northbound_history.csv"
        if not history_file.exists():
            return pd.DataFrame()
        try:
            return pd.read_csv(history_file)
        except Exception as e:
            logger.error(f"加载北向历史失败: {e}")
            return pd.DataFrame()

    def deduplicate_and_save(self, data: Dict) -> tuple[bool, str]:
        """去重并保存"""
        if not data.get('date'):
            return False, "数据无效"

        latest = self.load_latest_northbound()

        if latest and latest.get('date') == data['date']:
            return self.save_northbound(data), "已更新今日数据"
        else:
            return self.save_northbound(data), "新建数据文件"

    def clean_old(self):
        """清理旧数据"""
        self.clean_old_files("northbound", ext="json")


class FinancialsStorage(DataStorage):
    """季度财报存储"""

    def save_financials(self, df: pd.DataFrame) -> bool:
        """保存季度财报"""
        filename = self.get_today_filename("financials")
        return self.save_parquet(df, filename)

    def load_latest_financials(self) -> pd.DataFrame:
        """加载最新财报"""
        filename = self.get_latest_file("financials")
        return self.load_parquet(filename)

    def save_all_history(self, df: pd.DataFrame) -> bool:
        """保存完整历史（增量合并）"""
        history_file = self.data_dir / "financials_all.parquet"

        if history_file.exists():
            existing = pd.read_parquet(history_file)
            # 按 code + report_date 去重
            combined = pd.concat([existing, df], ignore_index=True)
            combined = combined.drop_duplicates(subset=['code', 'report_date'], keep='last')
        else:
            combined = df.copy()

        return self.save_parquet(combined, history_file)

    def deduplicate_and_save(self, df: pd.DataFrame) -> tuple[bool, str]:
        """去重并保存"""
        if df.empty:
            return False, "数据为空"

        # 保存当日快照
        saved = self.save_financials(df)

        # 同时更新历史
        self.save_all_history(df)

        return saved, "已保存数据"

    def clean_old(self):
        """清理旧数据（只清理快照，保留完整历史）"""
        self.clean_old_files("financials")


# 便捷函数
def get_market_storage() -> MarketStorage:
    return MarketStorage(MARKET_DIR)


def get_sector_storage() -> SectorFundStorage:
    return SectorFundStorage(SECTOR_DIR)


def get_northbound_storage() -> NorthboundStorage:
    return NorthboundStorage(NORTHBOUND_DIR)


def get_financials_storage() -> FinancialsStorage:
    return FinancialsStorage(FINANCIALS_DIR)