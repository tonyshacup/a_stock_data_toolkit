# A股数据工具包

本地A股行情数据采集与管理系统，支持每日全市场行情、板块资金流、北向资金、季度财报的自动采集、去重存储和便捷查询。

## 功能特性

| 数据类型 | 更新频率 | 数据源 | 存储格式 |
|---------|---------|-------|---------|
| 全市场行情 | 每日收盘后 | mootdx/腾讯财经 | Parquet |
| 板块资金流 | 每日收盘后 | 东方财富 push2 | Parquet |
| 北向资金 | 每日收盘后 | 同花顺 hsgtApi | JSON + CSV |
| 季度财报 | 每日/按需 | mootdx 财务快照 | Parquet |

### 核心功能

- ✅ 自动去重：同一天数据自动覆盖，避免重复
- ✅ 自动清理：自动删除超过保留期限的旧数据
- ✅ 防风控：内置东财接口请求限流，避免被封IP
- ✅ 多数据源：mootdx（TCP）优先，腾讯/东财备用
- ✅ 灵活查询：提供便捷的查询API，支持按代码/名称/时间筛选

## 安装

### 1. 克隆/创建项目

```bash
# 项目目录已创建在 ~/a_stock_data_toolkit
cd ~/a_stock_data_toolkit
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 验证安装

```bash
python -c "import mootdx; print('mootdx OK')"
python updater.py --type market  # 测试更新行情
```

## 目录结构

```
~/a_stock_data_toolkit/
├── config.py              # 配置文件
├── api.py                 # API 接口模块
├── storage.py             # 数据存储模块
├── updater.py             # 主更新脚本
├── query.py               # 数据查询模块
├── schedule_update.py     # 定时更新脚本
├── analyze.py             # 分析脚本示例
├── cleanup.py             # 清理旧数据脚本
├── requirements.txt       # 依赖列表
├── README.md             # 本文档
├── data/                  # 数据目录
│   ├── market/           # 全市场行情
│   ├── sector_fund/      # 板块资金流
│   ├── northbound/       # 北向资金
│   └── financials/       # 季度财报
└── logs/                  # 日志目录
    └── data_update.log   # 更新日志
```

## 快速开始

### 手动更新数据

```bash
# 更新所有数据
python updater.py

# 只更新某类数据
python updater.py --type market        # 全市场行情
python updater.py --type sector        # 板块资金流
python updater.py --type northbound    # 北向资金
python updater.py --type financials    # 季度财报
python updater.py --type index         # 指数数据

# 不使用mootdx（使用备用API）
python updater.py --type market --no-tdx

# 指定股票代码更新财报
python updater.py --type financials --codes 600519 000858 002475
```

### 定时更新（推荐）

使用 crontab 或 schedule_update.py 设置定时任务：

```bash
# 方式1：直接用crontab
crontab -e

# 添加以下内容（每15分钟检查一次）
*/15 9-16 * * 1-5 cd ~/a_stock_data_toolkit && python schedule_update.py --auto >> logs/cron.log 2>&1

# 方式2：使用schedule_update.py（支持自动判断）
# 每分钟检查，到时间自动更新
* * * * 1-5 cd ~/a_stock_data_toolkit && python schedule_update.py --auto >> logs/cron.log 2>&1
```

### 查询数据

```python
from query import get_market_query, get_sector_query, get_northbound_query, get_financials_query

# 查询全市场行情
mq = get_market_query()
df = mq.latest()
print(f"股票数量: {len(df)}")

# 查询涨跌幅榜
top_up = mq.top_movers(10, "up")
print(top_up)

# 搜索股票
stock = mq.search("茅台")
print(stock)

# 查询板块资金流
sq = get_sector_query()
top_inflows = sq.top_inflows(10, "industry")
print(top_inflows)

# 查询北向资金
nq = get_northbound_query()
summary = nq.summary(20)
print(summary)

# 查询股票财报
fq = get_financials_query()
financials = fq.by_code("600519")
print(financials)
```

## 数据查询API

### MarketQuery - 全市场行情

```python
mq = get_market_query()

mq.latest()              # 最新行情
mq.today()               # 今日行情
mq.by_code("600519")     # 按代码查询历史
mq.top_movers(10, "up")  # 涨幅榜
mq.search("茅台")        # 按名称/代码搜索
```

### SectorFundQuery - 板块资金流

```python
sq = get_sector_query()

sq.latest()                      # 最新数据
sq.top_inflows(10)               # 资金流入榜
sq.top_outflows(10)              # 资金流出榜
sq.by_name("白酒")                # 按板块名称查询
sq.industry_only()               # 仅行业板块
sq.concept_only()                # 仅概念板块
```

### NorthboundQuery - 北向资金

```python
nq = get_northbound_query()

nq.latest()          # 最新快照
nq.history(30)       # 历史数据（最近30天）
nq.summary(20)       # 统计摘要
```

### FinancialsQuery - 季度财报

```python
fq = get_financials_query()

fq.latest()                  # 最新财报
fq.by_code("600519")         # 按代码查询历史
fq.top_eps(10)               # EPS榜
fq.top_roe(10)               # ROE榜
fq.search("茅台")            # 按名称/代码搜索
```

## 配置说明

编辑 `config.py` 修改配置：

```python
# 数据保留策略
RETENTION_DAYS = 90        # 数据保留天数
MAX_DAILY_FILES = 120      # 每个数据类型最多保留多少天

# 东财防风控配置
EM_MIN_INTERVAL = 1.5      # 两次东财请求最小间隔(秒)

# 更新时间计划
UPDATE_TIMES = {
    "market": "15:30",      # 全市场行情：收盘后更新
    "sector_fund": "15:35", # 板块资金流：收盘后更新
    "northbound": "16:00",  # 北向资金：收盘后更新
    "financials": "20:00",  # 季度财报：晚上更新
}
```

## 数据存储

- **Parquet格式**：高效列式存储，适合大数据量
- **自动去重**：基于 `code + date` 或 `code + report_date` 去重
- **增量保存**：财报数据自动合并到历史文件

## 去重逻辑

### 全市场行情

- 同一天的数据会覆盖之前的当日数据
- 不同日期保存为新文件

### 板块资金流

- 同一天的数据会覆盖
- 区分行业板块和概念板块

### 北向资金

- 实时数据缓存到 `~/.tradingagents/cache/northbound_daily.csv`
- 每日快照保存为 JSON
- 历史数据自动追加

### 季度财报

- 每日快照保存为 `financials_YYYYMMDD.parquet`
- 历史数据合并到 `financials_all.parquet`
- 按 `code + report_date` 去重，保留最新

## 清理旧数据

```bash
# 清理所有旧数据
python cleanup.py

# 清理指定天数之前的数据
python cleanup.py --days 60
```

## 数据分析示例

```bash
# 运行分析脚本
python analyze.py
```

示例内容：
- 每日涨幅榜Top20
- 板块资金流入流出分析
- 北向资金趋势图
- 高ROE股票筛选
- 高增长股票筛选

## 常见问题

### Q: 更新时网络超时/失败？

A: 可能原因：
1. 海外IP无法连接mootdx TCP服务器 → 使用 `--no-tdx` 参数
2. 东财接口风控 → 增大 `config.py` 中的 `EM_MIN_INTERVAL`
3. 非交易时间 → 数据源未更新，等交易时间再试

### Q: mootdx 报错 "服务器不可达"？

A: 海外环境默认无法连接通达信TCP服务器。使用备用方案：
```bash
python updater.py --type market --no-tdx
```

### Q: 数据量很大，如何优化？

A: 1. 定期运行 `cleanup.py` 清理旧数据
2. 只更新需要的类型（如只更新北向资金）
3. 财报按需更新，只关注特定股票

### Q: 如何定时自动运行？

A: 使用 crontab：
```bash
crontab -e
# 每交易日收盘后更新
0 16 * * 1-5 cd ~/a_stock_data_toolkit && python updater.py
```

## 依赖

```
mootdx>=0.10      # TCP行情+财务
requests>=2.28    # HTTP请求
pandas>=2.0       # 数据处理
pyarrow>=12       # Parquet支持
```

## 数据源说明

| 数据类型 | 主数据源 | 备用数据源 | 说明 |
|---------|---------|-----------|------|
| 全市场行情 | mootdx (TCP) | 腾讯财经 | mootdx不封IP，海外需代理 |
| 板块资金流 | 东方财富 push2 | - | 已内置限流 |
| 北向资金 | 同花顺 hsgtApi | - | 自缓存历史模式 |
| 季度财报 | mootdx 财务快照 | - | 快速高效 |

## 风险提示

1. **数据仅供学习研究**，不构成投资建议
2. **东财接口有风控**，高频请求可能导致临时封禁
3. **海外环境**mootdx无法使用，需使用备用API
4. **非交易时间**部分数据源可能无更新

## License

MIT

## 更新日志

### v1.0.0 (2024-07-05)
- ✅ 全市场行情采集
- ✅ 板块资金流采集
- ✅ 北向资金采集
- ✅ 季度财报采集
- ✅ 自动去重逻辑
- ✅ 查询API
- ✅ 定时更新脚本
- ✅ 清理脚本

---

如有问题或建议，欢迎反馈！