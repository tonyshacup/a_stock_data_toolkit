# A股数据工具包 - 快速实施指南

## 🚀 立即开始重构

### 1. 准备工作

```bash
# 1. 备份当前代码
cp -r /Users/tony/a_stock_data_toolkit /Users/tony/a_stock_data_toolkit_backup

# 2. 进入项目目录
cd /Users/tony/a_stock_data_toolkit

# 3. 创建新的目录结构
mkdir -p core collectors processors analyzers services api web cli tests docs
```

### 2. 实施步骤（按优先级）

#### 步骤 1：核心模块重构（30分钟）

```python
# core/config.py - 新的配置管理器
"""
统一配置管理模块
"""

import os
from pathlib import Path
from typing import Dict, Any
import yaml

class ConfigManager:
    """配置管理器"""
    
    def __init__(self, config_file: str = "config.yaml"):
        self.config_file = Path(config_file)
        self.config = self._load_config()
    
    def _load_config(self) -> Dict[str, Any]:
        """加载配置"""
        default_config = {
            # 数据路径
            "base_dir": str(Path.home() / "a_stock_data_toolkit"),
            "data_dir": "data",
            "logs_dir": "logs",
            
            # API配置
            "user_agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
            
            # 防风控配置
            "em_min_interval": 1.5,
            
            # 数据保留
            "retention_days": 90,
            
            # 更新时间
            "update_times": {
                "market": "15:30",
                "sector_fund": "15:35",
                "northbound": "16:00",
                "financials": "20:00"
            }
        }
        
        # 如果配置文件存在，加载并合并
        if self.config_file.exists():
            with open(self.config_file, 'r', encoding='utf-8') as f:
                file_config = yaml.safe_load(f)
                default_config.update(file_config)
        
        return default_config
    
    def get(self, key: str, default=None):
        """获取配置值"""
        return self.config.get(key, default)
    
    def set(self, key: str, value: Any):
        """设置配置值"""
        self.config[key] = value
        self._save_config()
    
    def _save_config(self):
        """保存配置到文件"""
        with open(self.config_file, 'w', encoding='utf-8') as f:
            yaml.dump(self.config, f, default_flow_style=False, allow_unicode=True)
```

#### 步骤 2：数据采集器重构（45分钟）

```python
# collectors/base.py - 基础采集器
"""
数据采集器基类
"""

from abc import ABC, abstractmethod
import time
import random
import logging
from typing import Dict, Any, Optional
import pandas as pd

from core.config import ConfigManager
from core.rate_limiter import RateLimiter

logger = logging.getLogger(__name__)

class BaseCollector(ABC):
    """数据采集器基类"""
    
    def __init__(self, name: str):
        self.name = name
        self.config = ConfigManager()
        self.rate_limiter = RateLimiter(
            min_interval=self.config.get("em_min_interval", 1.5)
        )
    
    @abstractmethod
    def collect(self) -> Optional[pd.DataFrame]:
        """采集数据 - 子类必须实现"""
        pass
    
    def _safe_request(self, func, *args, **kwargs):
        """安全请求包装器"""
        try:
            self.rate_limiter.acquire()
            return func(*args, **kwargs)
        except Exception as e:
            logger.error(f"{self.name} 请求失败: {e}")
            return None
    
    def _validate_data(self, data: pd.DataFrame) -> bool:
        """验证数据"""
        if data is None or data.empty:
            return False
        
        # 基本验证
        if not isinstance(data, pd.DataFrame):
            return False
        
        return True
    
    def _save_data(self, data: pd.DataFrame, date: str):
        """保存数据"""
        if not self._validate_data(data):
            return False
        
        # 这里调用存储引擎保存数据
        from core.storage import StorageEngine
        storage = StorageEngine()
        return storage.save(self.name, data, date)
```

#### 步骤 3：存储引擎重构（30分钟）

```python
# core/storage.py - 存储引擎
"""
统一存储引擎
"""

import pandas as pd
from pathlib import Path
from typing import Optional, Dict, Any
import pyarrow as pa
import pyarrow.parquet as pq
from datetime import datetime

from core.config import ConfigManager

class StorageEngine:
    """存储引擎"""
    
    def __init__(self):
        self.config = ConfigManager()
        self.base_dir = Path(self.config.get("base_dir"))
        self.data_dir = self.base_dir / self.config.get("data_dir")
        self.data_dir.mkdir(parents=True, exist_ok=True)
    
    def save(self, data_type: str, data: pd.DataFrame, date: str) -> bool:
        """保存数据"""
        try:
            # 创建数据子目录
            type_dir = self.data_dir / data_type
            type_dir.mkdir(exist_ok=True)
            
            # 文件名
            file_name = f"{data_type}_{date}.parquet"
            file_path = type_dir / file_name
            
            # 保存为Parquet
            table = pa.Table.from_pandas(data)
            pq.write_table(table, file_path, compression='snappy')
            
            return True
        except Exception as e:
            print(f"保存失败: {e}")
            return False
    
    def load(self, data_type: str, date: str) -> Optional[pd.DataFrame]:
        """加载数据"""
        try:
            file_path = self.data_dir / data_type / f"{data_type}_{date}.parquet"
            if not file_path.exists():
                return None
            
            table = pq.read_table(file_path)
            return table.to_pandas()
        except Exception as e:
            print(f"加载失败: {e}")
            return None
    
    def cleanup(self, data_type: str, days: int = 90):
        """清理旧数据"""
        try:
            type_dir = self.data_dir / data_type
            if not type_dir.exists():
                return
            
            cutoff_date = datetime.now() - timedelta(days=days)
            
            for file_path in type_dir.glob("*.parquet"):
                file_date = datetime.strptime(file_path.stem.split('_')[1], '%Y%m%d')
                if file_date < cutoff_date:
                    file_path.unlink()
                    print(f"已删除: {file_path}")
        except Exception as e:
            print(f"清理失败: {e}")
```

#### 步骤 4：快速测试（15分钟）

```python
# tests/test_core.py - 核心模块测试
"""
快速测试核心模块
"""

import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

def test_config_manager():
    """测试配置管理器"""
    from core.config import ConfigManager
    
    config = ConfigManager()
    print(f"基础目录: {config.get('base_dir')}")
    print(f"数据目录: {config.get('data_dir')}")
    print(f"更新时间: {config.get('update_times')}")

def test_storage_engine():
    """测试存储引擎"""
    from core.storage import StorageEngine
    import pandas as pd
    
    # 创建测试数据
    test_data = pd.DataFrame({
        'code': ['600519', '000858'],
        'name': ['贵州茅台', '五粮液'],
        'price': [1680.0, 120.5]
    })
    
    # 测试保存
    storage = StorageEngine()
    success = storage.save('market', test_data, '20240705')
    print(f"保存结果: {success}")
    
    # 测试加载
    loaded_data = storage.load('market', '20240705')
    print(f"加载数据: {loaded_data is not None}")

if __name__ == "__main__":
    print("=== 测试核心模块 ===")
    test_config_manager()
    test_storage_engine()
    print("=== 测试完成 ===")
```

### 3. 立即执行的命令

```bash
# 1. 创建项目结构
cd /Users/tony/a_stock_data_toolkit
mkdir -p core collectors processors analyzers services api web cli tests docs

# 2. 创建核心文件
touch core/__init__.py
touch core/config.py
touch core/storage.py
touch core/rate_limiter.py
touch collectors/__init__.py
touch collectors/base.py
touch collectors/market.py
touch collectors/sector.py
touch processors/__init__.py
touch analyzers/__init__.py
touch services/__init__.py

# 3. 运行测试
python tests/test_core.py

# 4. 更新配置
echo "
base_dir: /Users/tony/a_stock_data_toolkit
data_dir: data
logs_dir: logs
em_min_interval: 1.5
retention_days: 90
update_times:
  market: '15:30'
  sector_fund: '15:35'
  northbound: '16:00'
  financials: '20:00'
" > config.yaml
```

### 4. 下一步行动

1. **立即完成**：创建核心模块框架（15分钟）
2. **今天完成**：重构市场数据采集器（1小时）
3. **本周完成**：实现所有基础采集器
4. **下周开始**：开发Web界面

### 5. 快速验证

```bash
# 进入项目目录
cd /Users/tony/a_stock_data_toolkit

# 运行快速测试
python -c "
from core.config import ConfigManager
from core.storage import StorageEngine
import pandas as pd

print('=== 核心模块测试 ===')
config = ConfigManager()
print('✓ 配置管理器加载成功')

storage = StorageEngine()
test_data = pd.DataFrame({
    'code': ['600519'], 
    'name': ['茅台'], 
    'price': [1680]
})
storage.save('test', test_data, '20240705')
loaded = storage.load('test', '20240705')
print('✓ 存储引擎测试成功')
"
```

### 6. 问题排查

如果遇到问题：

1. **导入错误**：检查 `__init__.py` 文件
2. **权限问题**：确保有写入权限
3. **路径问题**：使用绝对路径
4. **依赖问题**：运行 `pip install -r requirements.txt`

### 7. 实施建议

1. **小步快跑**：每个功能都要测试通过
2. **保持兼容**：保留原有文件作为参考
3. **版本控制**：使用Git管理变更
4. **定期备份**：重要文件及时备份

---

现在就开始重构吧！按照这个指南，你可以在1-2小时内完成核心架构的重构，为后续开发奠定坚实基础。