# A股全栈数据工具包 - 开发者指南

## 目录

1. [开发环境搭建](#开发环境搭建)
2. [项目结构](#项目结构)
3. [核心模块说明](#核心模块说明)
4. [数据采集器开发](#数据采集器开发)
5. [分析引擎开发](#分析引擎开发)
6. [API开发](#api开发)
7. [测试指南](#测试指南)
8. [代码规范](#代码规范)
9. [贡献指南](#贡献指南)

## 开发环境搭建

### 1. 基础环境

```bash
# 克隆项目
git clone https://github.com/your-username/a-stock-data-toolkit.git
cd a-stock-data-toolkit

# 创建开发环境
python3.9 -m venv venv-dev
source venv-dev/bin/activate

# 安装开发依赖
pip install -r requirements.txt
pip install pytest pytest-cov black flake8 mypy pre-commit

# 安装开发版本
pip install -e .
```

### 2. 开发工具配置

```bash
# 安装pre-commit hooks
pre-commit install

# 配置IDE (VSCode示例)
cat > .vscode/settings.json << EOF
{
    "python.linting.enabled": true,
    "python.linting.pylintEnabled": false,
    "python.linting.flake8Enabled": true,
    "python.formatting.provider": "black",
    "editor.formatOnSave": true,
    "files.associations": {
        "*.yaml": "yaml"
    }
}
EOF
```

### 3. 调试配置

```bash
# launch.json (VSCode调试配置)
cat > .vscode/launch.json << EOF
{
    "version": "0.2.0",
    "configurations": [
        {
            "name": "Python: Current File",
            "type": "python",
            "request": "launch",
            "program": "${file}",
            "console": "integratedTerminal",
            "justMyCode": true
        },
        {
            "name": "Web Server",
            "type": "python",
            "request": "launch",
            "module": "flask",
            "env": {
                "FLASK_APP": "web/app.py",
                "FLASK_DEBUG": "1"
            },
            "args": ["run", "--host=0.0.0.0", "--port=5000"],
            "jinja": true
        }
    ]
}
EOF
```

## 项目结构

```
a_stock_data_toolkit/
├── a_stock_data_toolkit/          # 主包
│   ├── __init__.py
│   ├── core/                      # 核心模块
│   │   ├── __init__.py
│   │   ├── config.py             # 配置管理
│   │   ├── database.py           # 数据库抽象层
│   │   ├── storage.py            # 存储引擎
│   │   └── cache.py              # 缓存管理
│   ├── collectors/                # 数据采集器
│   │   ├── __init__.py
│   │   ├── base.py               # 基础采集器
│   │   ├── market.py             # 行情采集
│   │   ├── sector.py             # 板块采集
│   │   ├── northbound.py         # 北向资金
│   │   ├── financials.py         # 财报数据
│   │   └── enhanced/             # 增强采集器
│   │       ├── dragon_tiger.py
│   │       ├── zhangting.py
│   │       ├── fund_flow.py
│   │       └── reports.py
│   ├── processors/                # 数据处理器
│   │   ├── __init__.py
│   │   ├── cleaner.py            # 数据清洗
│   │   ├── validator.py          # 数据验证
│   │   └── enricher.py           # 数据增强
│   ├── analyzers/                # 分析引擎
│   │   ├── __init__.py
│   │   ├── valuation.py          # 估值分析
│   │   ├── technical.py          # 技术分析
│   │   └── sentiment.py          # 情绪分析
│   ├── services/                 # 业务服务
│   │   ├── __init__.py
│   │   ├── sync.py              # 同步服务
│   │   ├── alert.py              # 告警服务
│   │   └── scheduler.py          # 调度服务
│   ├── api/                      # API接口
│   │   ├── __init__.py
│   │   ├── v1/                  # REST API
│   │   │   ├── __init__.py
│   │   │   └── main.py
│   │   └── websocket/           # WebSocket API
│   │       ├── __init__.py
│   │       ├── server.py
│   │       ├── manager.py
│   │       └── handlers.py
│   ├── web/                      # Web界面
│   │   ├── __init__.py
│   │   ├── app.py               # Flask应用
│   │   ├── static/              # 静态资源
│   │   └── templates/           # 模板文件
│   └── cli/                      # 命令行工具
│       ├── __init__.py
│       └── commands.py
├── tests/                        # 测试代码
│   ├── __init__.py
│   ├── test_core.py
│   ├── test_analyzers.py
│   ├── test_websocket.py
│   └── run_all_tests.py
├── docs/                         # 文档
│   ├── USER_MANUAL.md
│   ├── API_DOCUMENTATION.md
│   ├── DEPLOYMENT_GUIDE.md
│   └── DEVELOPER_GUIDE.md
├── data/                         # 数据目录
├── logs/                         # 日志目录
├── reports/                      # 报告目录
├── scripts/                      # 脚本文件
├── config.yaml                   # 配置文件
├── requirements.txt              # 依赖列表
├── setup.py                      # 安装脚本
├── start_web.sh                  # 启动脚本
└── README.md                     # 项目说明
```

## 核心模块说明

### 1. 配置管理 (core/config.py)

```python
# 使用示例
from core.config import config

# 获取配置值
base_dir = config.get('base_dir')
data_dir = config.get('data_dir')

# �嵌套配置
update_time = config.get('update_times.market')

# 设置配置
config.set('new.key', 'value')

# 环境变量支持
db_url = config.get('database.url', env_var='DATABASE_URL')
```

### 2. 数据库抽象层 (core/database.py)

```python
# 基础操作
from core.database import get_db

async def get_market_data(code: str):
    async with get_db() as db:
        query = "SELECT * FROM market_data WHERE code = $1 ORDER BY date DESC"
        return await db.fetch(query, code)

# 事务处理
async def update_market_data(data: List[Dict]):
    async with get_db() as db:
        async with db.transaction():
            for item in data:
                await db.execute(
                    "INSERT INTO market_data VALUES ($1, $2, $3)",
                    item['code'], item['date'], item['price']
                )
```

### 3. 存储引擎 (core/storage.py)

```python
from core.storage import StorageEngine

# 存储行情数据
storage = StorageEngine()
await storage.save_market(market_df, '2026-07-05')

# 查询数据
df = await storage.get_market_data('000001', '2026-07-01', '2026-07-05')

# 批量操作
await storage.batch_insert_financials(financial_data_list)
```

## 数据采集器开发

### 1. 基础采集器

```python
# collectors/base.py
from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional
from datetime import datetime

class BaseCollector(ABC):
    """数据采集器基类"""
    
    def __init__(self):
        self.rate_limiter = RateLimiter()
        self.validator = DataValidator()
    
    @abstractmethod
    async def collect(self) -> Optional[pd.DataFrame]:
        """采集数据"""
        pass
    
    @abstractmethod
    def validate_data(self, data: pd.DataFrame) -> bool:
        """验证数据"""
        pass
    
    async def safe_collect(self) -> Optional[pd.DataFrame]:
        """安全采集（带重试和验证）"""
        try:
            # 限流控制
            await self.rate_limiter.acquire()
            
            # 采集数据
            data = await self.collect()
            
            # 数据验证
            if data is not None and not data.empty:
                if self.validate_data(data):
                    return data
                else:
                    logger.warning("数据验证失败")
                    return None
            else:
                logger.warning("采集到的数据为空")
                return None
                
        except Exception as e:
            logger.error(f"采集数据失败: {e}")
            return None
```

### 2. 实现新的采集器

```python
# collectors/market.py
from collectors.base import BaseCollector

class MarketCollector(BaseCollector):
    """行情数据采集器"""
    
    def __init__(self):
        super().__init__()
        self.providers = ['mootdx', 'tencent']
    
    async def collect(self) -> Optional[pd.DataFrame]:
        """采集行情数据"""
        # 实现采集逻辑
        data = await self._fetch_from_providers()
        return data
    
    def validate_data(self, data: pd.DataFrame) -> bool:
        """验证行情数据"""
        required_columns = ['code', 'name', 'price', 'volume', 'date']
        return all(col in data.columns for col in required_columns)
    
    async def _fetch_from_providers(self) -> pd.DataFrame:
        """从多个数据源获取数据"""
        all_data = []
        
        for provider in self.providers:
            try:
                data = await self._fetch_from_provider(provider)
                if data is not None:
                    all_data.append(data)
            except Exception as e:
                logger.error(f"{provider}数据获取失败: {e}")
        
        # 合并和去重
        if all_data:
            combined_data = pd.concat(all_data, ignore_index=True)
            return combined_data.drop_duplicates(subset=['code', 'date'])
        return None
```

### 3. 增强采集器开发

```python
# collectors/enhanced/dragon_tiger.py
from collectors.base import BaseCollector

class DragonTigerCollector(BaseCollector):
    """龙虎榜数据采集器"""
    
    def __init__(self):
        super().__init__()
        self.api_url = "https://datacenter.eastmoney.com/api/data/get"
    
    async def collect(self) -> Optional[pd.DataFrame]:
        """采集龙虎榜数据"""
        try:
            # 构建请求参数
            params = {
                'type': 'RPT_DAILYTRADEORDER',
                'sty': 'SECUCODE',
                'ps': 50,
                'p': 1,
                'sr': -1
            }
            
            # 发送请求
            async with aiohttp.ClientSession() as session:
                async with session.get(self.api_url, params=params) as response:
                    data = await response.json()
                    
                    if data.get('result') and data['result'].get('data'):
                        return pd.DataFrame(data['result']['data'])
                    return None
                    
        except Exception as e:
            logger.error(f"龙虎榜数据采集失败: {e}")
            return None
    
    def validate_data(self, data: pd.DataFrame) -> bool:
        """验证龙虎榜数据"""
        required_columns = ['SECUCODE', 'ENTRUSTNAME', 'BUYAMT', 'SELLAMT', 'TRADEDATE']
        return all(col in data.columns for col in required_columns)
```

## 分析引擎开发

### 1. 估值分析器

```python
# analyzers/valuation.py
from analyzers.valuation import ValuationAnalyzer

# 扩展估值分析器
class EnhancedValuationAnalyzer(ValuationAnalyzer):
    """增强估值分析器"""
    
    def analyze_dcf(self, code: str) -> Dict[str, Any]:
        """DCF分析"""
        # 实现DCF模型
        pass
    
    def analyze_relative_valuation(self, code: str, peers: List[str]) -> Dict[str, Any]:
        """相对估值分析"""
        # 实现相对估值
        pass
    
    def get_valuation_history(self, code: str, years: int = 5) -> Dict[str, Any]:
        """获取估值历史"""
        # 实现估值历史追踪
        pass
```

### 2. 技术分析器

```python
# analyzers/technical.py
from analyzers.technical import TechnicalAnalyzer

# 扩展技术指标
class EnhancedTechnicalAnalyzer(TechnicalAnalyzer):
    """增强技术分析器"""
    
    def calculate_fibonacci(self, data: pd.DataFrame) -> Dict[str, float]:
        """计算斐波那契回调位"""
        high = data['high'].max()
        low = data['low'].min()
        
        return {
            'fib_0.236': high - 0.236 * (high - low),
            'fib_0.382': high - 0.382 * (high - low),
            'fib_0.5': high - 0.5 * (high - low),
            'fib_0.618': high - 0.618 * (high - low),
            'fib_0.786': high - 0.786 * (high - low)
        }
    
    def detect_patterns(self, data: pd.DataFrame) -> List[Dict[str, Any]]:
        """检测技术形态"""
        patterns = []
        
        # 头肩顶
        if self._detect_head_shoulders(data):
            patterns.append({
                'pattern': 'head_shoulders_top',
                'confidence': 0.8,
                'signal': 'sell'
            })
        
        # 双底
        if self._detect_double_bottom(data):
            patterns.append({
                'pattern': 'double_bottom',
                'confidence': 0.75,
                'signal': 'buy'
            })
        
        return patterns
```

### 3. 情绪分析器

```python
# analyzers/sentiment.py
from analyzers.sentiment import SentimentAnalyzer

# 扩展情绪分析
class EnhancedSentimentAnalyzer(SentimentAnalyzer):
    """增强情绪分析器"""
    
    def analyze_social_media_sentiment(self, code: str) -> Dict[str, Any]:
        """社交媒体情绪分析"""
        # 实现微博、股吧等情绪分析
        pass
    
    def analyze_news_sentiment(self, code: str) -> Dict[str, Any]:
        """新闻情绪分析"""
        # 实现新闻情绪分析
        pass
    
    def calculate_sentiment_index(self, code: str) -> Dict[str, Any]:
        """计算情绪综合指数"""
        # 综合各种情绪指标
        pass
```

## API开发

### 1. REST API开发

```python
# api/v1/main.py
from fastapi import APIRouter, Depends, HTTPException
from typing import List, Optional

router = APIRouter()

@router.get("/analysis/custom/{code}")
async def get_custom_analysis(
    code: str,
    indicators: Optional[List[str]] = None
):
    """自定义分析接口"""
    
    try:
        # 获取基础分析
        valuation = await get_valuation_analysis(code)
        technical = await get_technical_analysis(code)
        
        # 根据请求的指标过滤
        result = {
            "stock_code": code,
            "analysis_time": datetime.now().isoformat()
        }
        
        if indicators:
            for indicator in indicators:
                if indicator in valuation:
                    result[f"valuation_{indicator}"] = valuation[indicator]
                if indicator in technical:
                    result[f"technical_{indicator}"] = technical[indicator]
        else:
            result.update({
                "valuation": valuation,
                "technical": technical
            })
        
        return result
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
```

### 2. WebSocket开发

```python
# api/websocket/handlers.py
class CustomMessageHandler(BaseMessageHandler):
    """自定义消息处理器"""
    
    async def handle(self, user_id: str, message: Dict):
        """处理自定义消息"""
        try:
            message_type = message.get('message_type')
            
            if message_type == 'custom_analysis':
                # 自定义分析请求
                code = message.get('stock_code')
                indicators = message.get('indicators', [])
                
                result = await self._perform_custom_analysis(code, indicators)
                
                await self.connection_manager.send_to_user(user_id, {
                    "type": "custom_analysis_result",
                    "data": result,
                    "timestamp": datetime.now().isoformat()
                })
                
        except Exception as e:
            logger.error(f"处理自定义消息失败: {e}")
            await self.connection_manager.send_to_user(user_id, {
                "type": "error",
                "message": str(e),
                "timestamp": datetime.now().isoformat()
            })
```

### 3. API文档生成

```python
# 自动生成API文档
from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi

def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    
    openapi_schema = get_openapi(
        title="A股数据API",
        version="2.0.0",
        description="A股全栈数据工具包API文档",
        routes=app.routes,
    )
    
    # 添加自定义元数据
    openapi_schema["info"]["x-logo"] = {
        "url": "https://example.com/logo.png"
    }
    
    app.openapi_schema = openapi_schema
    return app.openapi_schema

app.openapi = custom_openapi
```

## 测试指南

### 1. 单元测试

```python
# tests/test_collectors.py
import pytest
from unittest.mock import Mock, patch
from collectors.market import MarketCollector

@pytest.fixture
def collector():
    return MarketCollector()

@pytest.mark.asyncio
async def test_collect_market_data(collector):
    """测试市场数据采集"""
    # Mock外部依赖
    with patch.object(collector, '_fetch_from_provider') as mock_fetch:
        mock_fetch.return_value = pd.DataFrame({
            'code': ['000001'],
            'name': ['测试股票'],
            'price': [10.0],
            'date': ['2026-07-05']
        })
        
        # 执行测试
        result = await collector.collect()
        
        # 验证结果
        assert result is not None
        assert len(result) == 1
        assert result.iloc[0]['code'] == '000001'

def test_validate_market_data(collector):
    """测试数据验证"""
    valid_data = pd.DataFrame({
        'code': ['000001'],
        'name': ['测试股票'],
        'price': [10.0],
        'volume': [1000000],
        'date': ['2026-07-05']
    })
    
    invalid_data = pd.DataFrame({
        'code': ['000001'],
        'name': ['测试股票']
        # 缺少必需字段
    })
    
    assert collector.validate_data(valid_data) == True
    assert collector.validate_data(invalid_data) == False
```

### 2. 集成测试

```python
# tests/integration/test_api_integration.py
import pytest
from fastapi.testclient import TestClient
from api.v1.main import app

client = TestClient(app)

def test_market_data_endpoint():
    """测试行情数据接口"""
    response = client.get("/api/v1/market/latest")
    
    assert response.status_code == 200
    data = response.json()
    assert data["success"] == True
    assert "data" in data
    assert len(data["data"]) > 0

def test_analysis_endpoint():
    """测试分析接口"""
    response = client.get("/api/v1/analysis/valuation/000001")
    
    assert response.status_code == 200
    data = response.json()
    assert data["success"] == True
    assert "data" in data
    assert "stock_code" in data["data"]
```

### 3. 性能测试

```python
# tests/performance/test_api_performance.py
import pytest
import asyncio
import time
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_api_concurrent_requests():
    """测试并发请求性能"""
    client = AsyncClient(base_url="http://localhost:5000")
    
    async def make_request():
        response = await client.get("/api/v1/market/latest")
        return response.status_code
    
    # 模拟100个并发请求
    tasks = [make_request() for _ in range(100)]
    start_time = time.time()
    
    results = await asyncio.gather(*tasks)
    
    end_time = time.time()
    duration = end_time - start_time
    
    # 验证结果
    assert all(result == 200 for result in results)
    assert duration < 10  # 100个请求应该在10秒内完成
    print(f"并发请求完成，耗时: {duration:.2f}秒")
```

## 代码规范

### 1. 代码格式化

```bash
# 使用black格式化代码
black a_stock_data_toolkit/ tests/

# 使用flake8检查代码风格
flake8 a_stock_data_toolkit/ tests/

# 使用mypy进行类型检查
mypy a_stock_data_toolkit/
```

### 2. 编码规范

```python
# 好的代码示例
class MarketDataCollector:
    """市场数据采集器"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.session = None
        self.rate_limiter = RateLimiter()
    
    async def collect_market_data(self, codes: List[str]) -> pd.DataFrame:
        """
        采集市场数据
        
        Args:
            codes: 股票代码列表
            
        Returns:
            市场数据DataFrame
        """
        if not codes:
            raise ValueError("股票代码列表不能为空")
            
        data = []
        for code in codes:
            try:
                code_data = await self._collect_single_code(code)
                if code_data is not None:
                    data.append(code_data)
            except Exception as e:
                logger.error(f"采集股票 {code} 失败: {e}")
                
        return pd.DataFrame(data)
    
    async def _collect_single_code(self, code: str) -> Optional[Dict]:
        """采集单只股票数据"""
        # 实现细节
        pass
```

### 3. 提交规范

```bash
# 提交信息格式
feat: 添加新的数据源支持
fix: 修复数据验证错误
docs: 更新API文档
test: 添加单元测试
refactor: 重构数据采集模块
style: 优化代码格式
chore: 更新依赖版本
```

## 贡献指南

### 1. Fork和克隆

```bash
# Fork项目到自己的账户
# 然后克隆到本地
git clone https://github.com/your-username/a-stock-data-toolkit.git
cd a-stock-data-toolkit
```

### 2. 创建分支

```bash
# 创建功能分支
git checkout -b feature/new-data-source

# 或者创建修复分支
git checkout -b fix/bug-description
```

### 3. 开发流程

```bash
# 拉取最新代码
git pull upstream main

# 开发新功能
git add .
git commit -m "feat: 添加新的数据源支持"

# 推送到自己的仓库
git push origin feature/new-data-source

# 创建Pull Request
```

### 4. Pull Request模板

```markdown
## 变更描述
简要描述这次变更的内容

## 变更类型
- [ ] 新功能 (feat)
- [ ] Bug修复 (fix)
- [ ] 文档更新 (docs)
- [ ] 性能优化 (perf)
- [ ] 代码重构 (refactor)

## 测试
- [ ] 单元测试通过
- [ ] 集成测试通过
- [ ] 性能测试通过

## 变更影响
- [ ] 不影响现有功能
- [ ] 性能影响评估
- [ ] 兼容性说明

## 相关Issue
Closes #123
```

### 5. 代码审查清单

- [ ] 代码符合项目规范
- [ ] 有适当的单元测试
- [ ] 文档已更新
- [ ] 性能无明显下降
- [ ] 不引入新的安全漏洞
- [ ] 错误处理完善
- [ ] 日志记录合理

---

*本文档最后更新时间：2026年7月5日*