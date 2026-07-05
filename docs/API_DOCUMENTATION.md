# A股全栈数据工具包 - API文档

## 目录

1. [概述](#概述)
2. [认证机制](#认证机制)
3. [REST API](#rest-api)
4. [WebSocket API](#websocket-api)
5. [数据模型](#数据模型)
6. [错误处理](#错误处理)
7. [SDK示例](#sdk示例)
8. [性能优化](#性能优化)
9. [限流策略](#限流策略)

## 概述

A股全栈数据工具包提供两种API接口：
- **REST API**: 适用于数据查询、分析计算等常规操作
- **WebSocket API**: 适用于实时数据推送、订阅通知等实时场景

### API基础信息

- **基础URL**: `http://localhost:5000`
- **API版本**: v1
- **数据格式**: JSON
- **字符编码**: UTF-8

### 响应格式

所有API都遵循统一的响应格式：

```json
{
  "success": true,
  "data": {},
  "message": "success",
  "timestamp": "2026-07-05T15:30:00Z"
}
```

### 字段说明

| 字段 | 类型 | 描述 |
|------|------|------|
| success | boolean | 请求是否成功 |
| data | Object | 响应数据 |
| message | string | 响应消息 |
| timestamp | string | 时间戳(ISO 8601格式) |

## 认证机制

### 1. 认证方式

目前支持以下认证方式：

- **无认证**: 开发环境使用
- **API密钥**: 生产环境推荐
- **OAuth2**: 企业版支持

### 2. API密钥认证

在请求头中添加：

```http
Authorization: Bearer your_api_key
```

### 3. 获取API密钥

```bash
# 通过API获取
curl -X POST "http://localhost:5000/api/v1/auth/generate-key" \
  -H "Content-Type: application/json" \
  -d '{"description": "测试应用", "permissions": ["read"]}'
```

## REST API

### 1. 行情数据接口

#### 1.1 获取最新行情

```http
GET /api/v1/market/latest
```

**响应示例**:
```json
{
  "success": true,
  "data": [
    {
      "code": "000001",
      "name": "平安银行",
      "price": 12.50,
      "change_pct": 2.5,
      "change_amount": 0.30,
      "volume": 10000000,
      "amount": 125000000,
      "turnover_rate": 1.2,
      "market_cap": 2000000000,
      "timestamp": "2026-07-05T15:30:00Z"
    }
  ],
  "message": "success",
  "timestamp": "2026-07-05T15:30:00Z"
}
```

**参数**:
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| limit | int | 否 | 返回数量限制，默认50 |

#### 1.2 获取今日行情

```http
GET /api/v1/market/today
```

**响应示例**: 同最新行情接口

#### 1.3 获取历史行情

```http
GET /api/v1/market/history?code=000001&days=30&start_date=2026-06-01&end_date=2026-07-05
```

**参数**:
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| code | string | 是 | 股票代码 |
| days | int | 否 | 天数，默认7 |
| start_date | string | 否 | 开始日期(YYYY-MM-DD) |
| end_date | string | 否 | 结束日期(YYYY-MM-DD) |
| adjust | string | 否 | 复权类型(none/qfq/hfq)，默认none |

#### 1.4 获取实时行情

```http
GET /api/v1/market/realtime
```

**响应示例**:
```json
{
  "success": true,
  "data": {
    "websocket_url": "ws://localhost:5000/ws/user_id",
    "subscription_topics": ["market_realtime", "market_batch"],
    "message": "使用WebSocket连接获取实时数据"
  },
  "message": "success",
  "timestamp": "2026-07-05T15:30:00Z"
}
```

### 2. 板块数据接口

#### 2.1 获取板块资金流

```http
GET /api/v1/sector/fund?days=7&ranking_type=change_pct
```

**参数**:
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| days | int | 否 | 天数，默认7 |
| ranking_type | string | 否 | 排序类型(change_pct/amount/volume)，默认change_pct |

**响应示例**:
```json
{
  "success": true,
  "data": [
    {
      "sector": "银行",
      "net_inflow": 50000000,
      "stocks_count": 25,
      "avg_change_pct": 1.5,
      "top_stocks": ["000001", "002142"],
      "timestamp": "2026-07-05T15:30:00Z"
    }
  ],
  "message": "success",
  "timestamp": "2026-07-05T15:30:00Z"
}
```

#### 2.2 获取板块排名

```http
GET /api/v1/sector/ranking?ranking_type=turnover_rate&limit=20
```

**参数**:
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| ranking_type | string | 是 | 排序类型 |
| limit | int | 否 | 返回数量，默认20 |

### 3. 北向资金接口

#### 3.1 获取最新北向资金

```http
GET /api/v1/northbound/latest
```

**响应示例**:
```json
{
  "success": true,
  "data": {
    "date": "2026-07-05",
    "net_inflow": 200000000,
    "cumulative_inflow": 1500000000,
    "stocks_count": 500,
    "sh_connect_net": 100000000,
    "sz_connect_net": 100000000,
    "timestamp": "2026-07-05T15:30:00Z"
  },
  "message": "success",
  "timestamp": "2026-07-05T15:30:00Z"
}
```

#### 3.2 获取北向资金历史

```http
GET /api/v1/northbound/history?days=30
```

### 4. 增强数据接口

#### 4.1 获取龙虎榜数据

```http
GET /api/v1/enhanced/dragon-tiger?limit=20&date=2026-07-05
```

**参数**:
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| limit | int | 否 | 返回数量，默认20 |
| date | string | 否 | 日期(YYYY-MM-DD)，默认当天 |

#### 4.2 获取涨停池数据

```http
GET /api/v1/enhanced/zhangting?limit=50&limit_type=limit_up
```

**参数**:
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| limit | int | 否 | 返回数量，默认50 |
| limit_type | string | 否 | 涨跌停类型(limit_up/limit_down)，默认limit_up |

#### 4.3 获取个股资金流

```http
GET /api/v1/enhanced/fund-flow?code=000001&days=7
```

**参数**:
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| code | string | 是 | 股票代码 |
| days | int | 否 | 天数，默认7 |

#### 4.4 获取研报数据

```http
GET /api/v1/enhanced/reports?limit=20&source=eastmoney
```

**参数**:
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| limit | int | 否 | 返回数量，默认20 |
| source | string | 否 | 数据来源(eastmoney/sina)，默认all |

### 5. 分析数据接口

#### 5.1 估值分析

```http
GET /api/v1/analysis/valuation/000001
```

**响应示例**:
```json
{
  "success": true,
  "data": {
    "stock_code": "000001",
    "analysis_time": "2026-07-05T15:30:00Z",
    "pe_analysis": {
      "current_pe": 12.5,
      "pe_percentile": 65.0,
      "digestion_days": 15,
      "valuation_status": "合理",
      "industry_pe": 10.0,
      "pe_vs_industry": 25.0
    },
    "peg_analysis": {
      "peg_ratio": 1.2,
      "growth_rate": 15.0,
      "assessment": "合理"
    },
    "pb_analysis": {
      "current_pb": 1.5,
      "pb_percentile": 60.0,
      "assessment": "合理"
    },
    "assessment": {
      "positive_signals": 3,
      "metrics_count": 5,
      "overall_assessment": "中性"
    },
    "recommendation": "持有",
    "valuation_score": 72,
    "risk_level": "中等风险"
  },
  "message": "success",
  "timestamp": "2026-07-05T15:30:00Z"
}
```

#### 5.2 技术分析

```http
GET /api/v1/analysis/technical/000001?days=60&timeframes=short,medium,long
```

**参数**:
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| days | int | 否 | 分析天数，默认60 |
| timeframes | string | 否 | 时间周期(short/medium/long)，默认all |

**响应示例**:
```json
{
  "success": true,
  "data": {
    "stock_code": "000001",
    "analysis_time": "2026-07-05T15:30:00Z",
    "indicators": {
      "ma5": 12.3,
      "ma10": 12.1,
      "ma20": 11.8,
      "ma60": 11.5,
      "rsi_14": 65.0,
      "macd_signal": "金叉",
      "macd_hist": 0.1,
      "kdj_k": 75.0,
      "kdj_d": 70.0,
      "kdj_j": 80.0,
      "bb_upper": 13.5,
      "bb_middle": 12.0,
      "bb_lower": 10.5,
      "volume_ratio": 1.5
    },
    "pattern_analysis": {
      "pattern_type": "上升通道",
      "confidence": 80,
      "pattern_description": "股价沿上升通道运行"
    },
    "trend_analysis": {
      "ma_trend": "上涨",
      "price_trend": "上涨",
      "momentum": "强势"
    },
    "trading_signal": {
      "recommendation": "买入",
      "signal_strength": 75,
      "entry_price": 12.0,
      "stop_loss": 11.5,
      "take_profit": 13.0
    },
    "technical_score": 78,
    "risk_assessment": "中等风险"
  },
  "message": "success",
  "timestamp": "2026-07-05T15:30:00Z"
}
```

#### 5.3 情绪分析

```http
GET /api/v1/analysis/sentiment/000001
```

**响应示例**:
```json
{
  "success": true,
  "data": {
    "stock_code": "000001",
    "analysis_time": "2026-07-05T15:30:00Z",
    "individual_sentiment": {
      "sentiment_score": 75,
      "attention_level": 80,
      "recommendation_trend": "上调",
      "report_count": 10,
      "positive_ratio": 60
    },
    "market_sentiment": {
      "overall_sentiment": 65,
      "fear_greed_index": 70,
      "market_momentum": "上涨",
      "volatility": 0.15
    },
    "sentiment_score": 72,
    "sentiment_trend": {
      "trend_direction": "上升",
      "average_score": 70,
      "volatility": 0.1
    },
    "market_heat": "热度较高",
    "recommendation": "买入",
    "confidence": "高"
  },
  "message": "success",
  "timestamp": "2026-07-05T15:30:00Z"
}
```

#### 5.4 综合分析

```http
GET /api/v1/analysis/comprehensive/000001
```

**响应示例**:
```json
{
  "success": true,
  "data": {
    "stock_code": "000001",
    "analysis_time": "2026-07-05T15:30:00Z",
    "valuation_analysis": {
      "score": 75,
      "recommendation": "持有",
      "key_metrics": {
        "pe_status": "合理",
        "peg_status": "合理",
        "pb_status": "低估"
      }
    },
    "technical_analysis": {
      "score": 78,
      "recommendation": "买入",
      "key_signals": {
        "trend": "上涨",
        "momentum": "强势",
        "support": "11.5"
      }
    },
    "sentiment_analysis": {
      "score": 72,
      "recommendation": "买入",
      "key_factors": {
        "market_heat": "高",
        "attention": "高",
        "confidence": "高"
      }
    },
    "overall_assessment": {
      "total_score": 75,
      "consensus_signal": "买入",
      "risk_level": "中等",
      "investment_horizon": "中长期"
    }
  },
  "message": "success",
  "timestamp": "2026-07-05T15:30:00Z"
}
```

### 6. 数据同步接口

#### 6.1 获取同步状态

```http
GET /api/v1/sync/status
```

**响应示例**:
```json
{
  "success": true,
  "data": {
    "market_sync": "完成",
    "sector_sync": "完成",
    "northbound_sync": "完成",
    "enhanced_sync": "进行中",
    "last_update": "2026-07-05 15:30:00",
    "next_update": "2026-07-06 15:30:00",
    "sync_stats": {
      "total_stocks": 5000,
      "updated_stocks": 4800,
      "sync_time": "2026-07-05 15:28:15",
      "success_rate": 96.0
    }
  },
  "message": "success",
  "timestamp": "2026-07-05T15:30:00Z"
}
```

#### 6.2 触发数据同步

```http
POST /api/v1/sync/trigger
```

**请求体**:
```json
{
  "data_sources": ["market", "sector", "northbound", "enhanced"],
  "async": true,
  "priority": "high"
}
```

**响应示例**:
```json
{
  "success": true,
  "data": {
    "task_id": "sync_20260705153000",
    "status": "queued",
    "message": "同步任务已启动"
  },
  "message": "success",
  "timestamp": "2026-07-05T15:30:00Z"
}
```

### 7. 系统管理接口

#### 7.1 健康检查

```http
GET /api/v1/health
```

**响应示例**:
```json
{
  "success": true,
  "data": {
    "status": "healthy",
    "timestamp": "2026-07-05T15:30:00Z",
    "version": "2.0.0",
    "uptime": "1天5小时30分钟",
    "database": "connected",
    "redis": "connected",
    "disk_usage": "45%"
  },
  "message": "success",
  "timestamp": "2026-07-05T15:30:00Z"
}
```

#### 7.2 获取系统统计

```http
GET /api/v1/stats
```

#### 7.3 WebSocket统计

```http
GET /api/v1/websocket/stats
```

## WebSocket API

### 1. 连接WebSocket

```javascript
const ws = new WebSocket('ws://localhost:5000/ws/user_001');
```

### 2. 订阅管理

#### 订阅主题

```javascript
ws.send(JSON.stringify({
  type: 'subscribe',
  topic: 'market_realtime'
}));
```

#### 取消订阅

```javascript
ws.send(JSON.stringify({
  type: 'unsubscribe',
  topic: 'market_realtime'
}));
```

#### 获取订阅状态

```javascript
ws.send(JSON.stringify({
  type: 'get_subscription_status'
}));
```

### 3. 消息类型

#### 3.1 市场数据消息

**请求**:
```json
{
  "message_type": "market_data",
  "data_type": "latest",
  "stock_code": "000001",
  "limit": 50
}
```

**响应**:
```json
{
  "type": "market_data_batch",
  "data": [...],
  "count": 50,
  "timestamp": "2026-07-05T15:30:00Z"
}
```

#### 3.2 板块数据消息

**请求**:
```json
{
  "message_type": "sector_data",
  "data_type": "fund_flow"
}
```

**响应**:
```json
{
  "type": "sector_fund_flow",
  "data": [...],
  "timestamp": "2026-07-05T15:30:00Z"
}
```

#### 3.3 分析数据消息

**请求**:
```json
{
  "message_type": "analysis",
  "analysis_type": "technical",
  "stock_code": "000001"
}
```

**响应**:
```json
{
  "type": "analysis_technical",
  "stock_code": "000001",
  "data": {...},
  "timestamp": "2026-07-05T15:30:00Z"
}
```

#### 3.4 告警消息

**设置告警**:
```json
{
  "message_type": "alert",
  "action": "set",
  "alert_data": {
    "type": "price",
    "stock_code": "000001",
    "condition": "above",
    "threshold": 12.0
  }
}
```

**告警触发**:
```json
{
  "type": "alert_triggered",
  "alert_type": "price",
  "data": {
    "stock_code": "000001",
    "condition": "above",
    "threshold": 12.0,
    "current_price": 12.5,
    "message": "股价突破12.0元"
  },
  "timestamp": "2026-07-05T15:30:00Z"
}
```

### 4. 心跳检测

```javascript
// 发送ping
ws.send(JSON.stringify({
  "type": "ping"
}));

// 接收pong
{
  "type": "pong",
  "timestamp": "2026-07-05T15:30:00Z"
}
```

## 数据模型

### 1. 行情数据模型

```python
class MarketData(BaseModel):
    code: str                    # 股票代码
    name: str                    # 股票名称
    price: float                 # 当前价格
    change_pct: float            # 涨跌幅(%)
    change_amount: float         # 涨跌额
    open: float                  # 开盘价
    high: float                  # 最高价
    low: float                   # 最低价
    volume: int                 # 成交量
    amount: float                # 成交额
    turnover_rate: float         # 换手率
    market_cap: float            # 市值
    timestamp: datetime          # 时间戳
```

### 2. 板块资金流模型

```python
class SectorFundFlow(BaseModel):
    sector: str                  # 板块名称
    net_inflow: float            # 净流入
    stocks_count: int            # 股票数量
    avg_change_pct: float        # 平均涨跌幅
    top_stocks: List[str]        # 领涨股票
    timestamp: datetime          # 时间戳
```

### 3. 估值分析模型

```python
class ValuationAnalysis(BaseModel):
    stock_code: str              # 股票代码
    current_pe: float            # 当前PE
    pe_percentile: float         # PE分位数
    digestion_days: int          # PE消化天数
    valuation_status: str       # 估值状态
    peg_ratio: float             # PEG比率
    growth_rate: float           # 增长率
    current_pb: float            # 当前PB
    pb_percentile: float         # PB分位数
    recommendation: str          # 投资建议
    valuation_score: int         # 估值评分(0-100)
    risk_level: str              # 风险等级
```

### 4. 技术分析模型

```python
class TechnicalAnalysis(BaseModel):
    stock_code: str              # 股票代码
    ma5: float                   # 5日均线
    ma10: float                  # 10日均线
    ma20: float                  # 20日均线
    ma60: float                  # 60日均线
    rsi_14: float                # 14日RSI
    macd_signal: str             # MACD信号
    macd_hist: float              # MACD柱状图
    kdj_k: float                 # KDJ K值
    kdj_d: float                 # KDJ D值
    bb_upper: float              # 布林带上轨
    bb_middle: float             # 布林带中轨
    bb_lower: float              # 布林带下轨
    trading_signal: str          # 交易信号
    technical_score: int         # 技术评分(0-100)
```

## 错误处理

### 1. 错误响应格式

```json
{
  "success": false,
  "data": null,
  "message": "错误描述",
  "error_code": "ERROR_CODE",
  "timestamp": "2026-07-05T15:30:00Z"
}
```

### 2. 错误码表

| 错误码 | HTTP状态码 | 描述 |
|--------|------------|------|
| SUCCESS | 200 | 成功 |
| BAD_REQUEST | 400 | 请求参数错误 |
| UNAUTHORIZED | 401 | 未授权 |
| FORBIDDEN | 403 | 禁止访问 |
| NOT_FOUND | 404 | 资源不存在 |
| RATE_LIMITED | 429 | 请求频率超限 |
| INTERNAL_ERROR | 500 | 服务器内部错误 |
| SERVICE_UNAVAILABLE | 503 | 服务不可用 |

### 3. 错误处理示例

```javascript
// 错误处理示例
fetch('/api/v1/market/latest')
  .then(response => {
    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }
    return response.json();
  })
  .then(data => {
    if (!data.success) {
      console.error('API错误:', data.message);
    }
  })
  .catch(error => {
    console.error('请求失败:', error);
  });
```

## SDK示例

### 1. Python SDK

```python
import requests
from datetime import datetime

class AStockClient:
    def __init__(self, base_url="http://localhost:5000"):
        self.base_url = base_url
        self.session = requests.Session()
    
    def get_latest_market(self, limit=50):
        """获取最新行情"""
        response = self.session.get(
            f"{self.base_url}/api/v1/market/latest",
            params={"limit": limit}
        )
        response.raise_for_status()
        return response.json()
    
    def get_valuation_analysis(self, stock_code):
        """获取估值分析"""
        response = self.session.get(
            f"{self.base_url}/api/v1/analysis/valuation/{stock_code}"
        )
        response.raise_for_status()
        return response.json()
    
    def subscribe_websocket(self, user_id, topics):
        """订阅WebSocket"""
        ws_url = f"ws://localhost:5000/ws/{user_id}"
        return websocket.create_connection(ws_url)

# 使用示例
client = AStockClient()

# 获取行情数据
market_data = client.get_latest_market()
print(market_data)

# 获取分析数据
analysis = client.get_valuation_analysis("000001")
print(analysis)
```

### 2. JavaScript SDK

```javascript
class AStockSDK {
  constructor(baseUrl = 'http://localhost:5000') {
    this.baseUrl = baseUrl;
    this.wsUrl = 'ws://localhost:5000';
  }

  // REST API调用
  async getLatestMarket(limit = 50) {
    const response = await fetch(`${this.baseUrl}/api/v1/market/latest?limit=${limit}`);
    return await response.json();
  }

  async getValuationAnalysis(code) {
    const response = await fetch(`${this.baseUrl}/api/v1/analysis/valuation/${code}`);
    return await response.json();
  }

  // WebSocket连接
  connectWebSocket(userId, onMessage) {
    const ws = new WebSocket(`${this.wsUrl}/ws/${userId}`);
    
    ws.onopen = () => {
      console.log('WebSocket连接已建立');
    };
    
    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);
      onMessage(data);
    };
    
    ws.onclose = () => {
      console.log('WebSocket连接已关闭');
    };
    
    return ws;
  }

  // 订阅主题
  subscribe(ws, topic) {
    ws.send(JSON.stringify({
      type: 'subscribe',
      topic: topic
    }));
  }
}

// 使用示例
const sdk = new AStockSDK();

// REST API调用
sdk.getLatestMarket().then(data => {
  console.log('行情数据:', data);
});

// WebSocket订阅
const ws = sdk.connectWebSocket('user_001', (data) => {
  console.log('收到数据:', data);
});

sdk.subscribe(ws, 'market_realtime');
```

### 3. React Hook示例

```javascript
import { useState, useEffect } from 'react';

function useMarketData() {
  const [data, setData] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const fetchData = async () => {
      try {
        setLoading(true);
        const response = await fetch('/api/v1/market/latest');
        const result = await response.json();
        
        if (result.success) {
          setData(result.data);
        } else {
          setError(result.message);
        }
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    };

    fetchData();
    const interval = setInterval(fetchData, 30000); // 30秒刷新

    return () => clearInterval(interval);
  }, []);

  return { data, loading, error };
}

// 组件使用
function MarketBoard() {
  const { data, loading, error } = useMarketData();

  if (loading) return <div>加载中...</div>;
  if (error) return <div>错误: {error}</div>;

  return (
    <div className="market-board">
      {data.map(stock => (
        <div key={stock.code}>
          {stock.name}: {stock.price} ({stock.change_pct}%)
        </div>
      ))}
    </div>
  );
}
```

## 性能优化

### 1. 请求优化

#### 批量请求
```javascript
// 错误：单个请求
for (const code of codes) {
  await fetch(`/api/v1/market/latest?code=${code}`);
}

// 正确：批量请求
await fetch(`/api/v1/market/latest?codes=${codes.join(',')}`);
```

#### 数据缓存
```javascript
// 使用本地缓存
const cache = new Map();

async function getMarketData(code) {
  if (cache.has(code)) {
    return cache.get(code);
  }
  
  const data = await fetch(`/api/v1/market/latest?code=${code}`);
  cache.set(code, data);
  return data;
}
```

#### 分页加载
```javascript
// 分页获取数据
async function getMarketData(page = 1, pageSize = 50) {
  const response = await fetch(
    `/api/v1/market/latest?page=${page}&page_size=${pageSize}`
  );
  return response.json();
}
```

### 2. WebSocket优化

#### 连接复用
```javascript
// 单例WebSocket连接
class WebSocketManager {
  constructor() {
    if (!WebSocketManager.instance) {
      this.ws = null;
      WebSocketManager.instance = this;
    }
    return WebSocketManager.instance;
  }

  connect(url) {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
      this.ws = new WebSocket(url);
    }
    return this.ws;
  }
}
```

#### 消息节流
```javascript
// 消息节流
class ThrottledWebSocket {
  constructor(ws, delay = 1000) {
    this.ws = ws;
    this.delay = delay;
    this.messageQueue = [];
    this.timer = null;
  }

  send(data) {
    this.messageQueue.push(data);
    
    if (!this.timer) {
      this.timer = setTimeout(() => {
        const batch = this.messageQueue.splice(0, 10);
        this.ws.send(JSON.stringify({
          type: 'batch',
          messages: batch
        }));
        this.timer = null;
      }, this.delay);
    }
  }
}
```

### 3. 数据压缩

```javascript
// 启用gzip压缩
fetch('/api/v1/market/latest', {
  headers: {
    'Accept-Encoding': 'gzip'
  }
})
.then(response => response.json())
.then(data => {
  console.log(data);
});
```

## 限流策略

### 1. 限流机制

系统采用多层次的限流策略：

- **IP限流**: 每个IP每分钟最多100次请求
- **API密钥限流**: 每个密钥每分钟最多1000次请求
- **用户限流**: 每个用户每分钟最多500次请求
- **WebSocket限流**: 每个连接每秒最多10条消息

### 2. 限流响应

当请求超限时，返回429状态码：

```json
{
  "success": false,
  "data": null,
  "message": "请求频率超限，请稍后重试",
  "error_code": "RATE_LIMITED",
  "retry_after": 60,
  "timestamp": "2026-07-05T15:30:00Z"
}
```

### 3. 限流重试

```javascript
// 带重试机制的请求
async function fetchWithRetry(url, options = {}, maxRetries = 3) {
  for (let i = 0; i < maxRetries; i++) {
    try {
      const response = await fetch(url, options);
      
      if (response.status === 429) {
        const retryAfter = parseInt(response.headers.get('Retry-After') || 60);
        await new Promise(resolve => setTimeout(resolve, retryAfter * 1000));
        continue;
      }
      
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      
      return await response.json();
    } catch (error) {
      if (i === maxRetries - 1) throw error;
      await new Promise(resolve => setTimeout(resolve, 1000 * (i + 1)));
    }
  }
}
```

---

*本文档最后更新时间：2026年7月5日*