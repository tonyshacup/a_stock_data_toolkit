# A股全栈数据工具包 V2.0

基于 a-stock-data 技能增强的本地A股数据采集、存储、分析系统，支持每日全市场行情、板块资金流、北向资金、季度财报以及更多增强数据源。

## 🚀 快速开始

```bash
# 1. 运行快速启动脚本（推荐）
python quick_start.py

# 2. 安装依赖
pip install -r requirements.txt

# 3. 更新数据
python updater.py --type all                    # 基础数据
python enhanced_updater.py --type all            # 增强数据

# 4. 定时更新
python schedule_update.py --auto                 # 自动判断时间更新
```

## 📊 数据源与功能

### 核心数据源

| 数据类型 | 更新频率 | 数据源 | 存储格式 |
|---------|---------|-------|---------|
| **全市场行情** | 每日收盘后 | mootdx/腾讯财经 | Parquet |
| **板块资金流** | 每日收盘后 | 东方财富 push2 | Parquet |
| **北向资金** | 每日收盘后 | 同花顺 hsgtApi | JSON + CSV |
| **季度财报** | 每日/按需 | mootdx 财务快照 | Parquet |
| **行业板块排名** | 每日收盘后 | 东财行业板块 | Parquet |
| **涨停板池** | 实时/盘中 | 东财 push2ex | Parquet |
| **龙虎榜** | 每日收盘后 | 东财数据中心 | Parquet |
| **同花顺热点** | 当日强势股 | 同花顺 | Parquet |
| **个股资金流** | 120日累计 | 东财 push2his | Parquet |
| **研报数据** | 按需更新 | 东财 reportapi | Parquet |

### 增强功能

- ✅ **防风控机制**：内置东财接口限流，避免IP被封
- ✅ **智能去重**：同一天数据自动覆盖，支持增量更新
- ✅ **多源备份**：mootdx优先，腾讯/东财备用
- ✅ **批量处理**：支持批量获取个股增强数据
- ✅ **市场情绪**：涨停数量、龙虎榜、热点题材分析
- ✅ **估值分析**：PE消化时间、PEG计算、投资框架
- ✅ **板块轮动**：行业动量信号、产业链分析
- ✅ **技术分析**：支撑阻力、量价分析、RSI指标

## 🗂️ 目录结构

```
a_stock_data_toolkit/
├── config.py              # 配置文件
├── api.py                 # 基础API接口
├── enhanced_api.py        # 增强版API（新增）
├── storage.py             # 数据存储模块
├── query.py               # 数据查询接口
├── updater.py             # 基础更新脚本
├── enhanced_updater.py    # 增强更新脚本（新增）
├── schedule_update.py     # 定时更新脚本
├── analysis.py            # 数据分析模块（新增）
├── quick_start.py         # 快速启动脚本（新增）
├── cleanup.py             # 清理脚本
├── requirements.txt       # 依赖列表
├── README.md              # 基础文档
├── README_ENHANCED.md     # 本文档（增强版）
├── data/                  # 数据目录
│   ├── market/            # 全市场行情
│   ├── sector_fund/      # 板块资金流
│   ├── northbound/       # 北向资金
│   ├── financials/       # 季度财报
│   └── enhanced/         # 增强数据（新增）
│       ├── dragon_tiger/ # 龙虎榜
│       ├── fund_flow/    # 个股资金流
│       ├── industry/     # 行业板块
│       ├── reports/      # 研报数据
│       ├── zhangting/    # 涨停板池
│       ├── hot_stocks/   # 同花顺热点
│       └── sentiment/    # 市场情绪
└── logs/                  # 日志目录
    └── data_update.log   # 更新日志
```

## 📋 使用示例

### 1. 数据查询

```python
from query import get_market_query, get_sector_query, get_northbound_query, get_financials_query

# 全市场行情查询
mq = get_market_query()
latest = mq.latest()                    # 最新行情
top_up = mq.top_movers(10, "up")        # 涨幅榜
stock = mq.search("茅台")              # 搜索股票

# 板块资金流查询
sq = get_sector_query()
sector_flow = sq.top_inflows(10)       # 资金流入榜
industry_only = sq.industry_only()      # 仅行业板块

# 北向资金查询
nq = get_northbound_query()
summary = nq.summary(20)               # 20日统计
history = nq.history(30)              # 30日历史

# 财报查询
fq = get_financials_query()
financials = fq.by_code("600519")      # 茅台财报
top_eps = fq.top_eps(10)               # EPS榜
top_roe = fq.top_roe(10)               # ROE榜
```

### 2. 增强数据查询

```python
from enhanced_api import (
    get_dragon_tiger_board,
    get_zhangting_pool,
    get_industry_comparison,
    get_stock_blocks,
    market_sentiment_analysis
)

# 龙虎榜（净买入>1000万）
dtb = get_dragon_tiger_board(min_net_buy=1000)

# 涨停板池
zt = get_zhangting_pool()

# 行业板块排名
industry = get_industry_comparison(50)

# 个股所属板块
blocks = get_stock_blocks("600519")

# 市场情绪分析
sentiment = market_sentiment_analysis()
```

### 3. 数据分析

```python
from analysis import generate_daily_analysis, analyze_stock_valuation, find_high_roe_stocks

# 生成每日分析报告
report = generate_daily_analysis()

# 分析单只股票估值
valuation = analyze_stock_valuation("600519")

# 筛选高ROE股票
high_roe = find_high_roe_stocks(min_roe=15, min_revenue=10)

# 查看投资建议
print(valuation['recommendation'])
```

### 4. 批量处理增强数据

```python
from enhanced_api import get_enhanced_stock_data

# 批量获取多只股票的增强数据
codes = ['600519', '000858', '002475', '300750']
enhanced_data = get_enhanced_stock_data(codes)

# 查看某只股票的板块归属
print(enhanced_data['600519']['blocks']['concept_tags'])
```

## ⚙️ 配置说明

### 基础配置 (config.py)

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

### 增强配置

- **mootdx客户端**: 自动选择可用服务器，支持海外IP代理
- **东财防风控**: 串行请求+随机抖动+会话复用
- **数据去重**: 基于日期和股票代码的智能去重逻辑

## 🔄 更新策略

### 手动更新

```bash
# 更新所有基础数据
python updater.py

# 只更新特定类型
python updater.py --type market        # 行情
python updater.py --type sector        # 板块
python updater.py --type northbound    # 北向
python updater.py --type financials    # 财报

# 使用备用API（无mootdx）
python updater.py --no-tdx

# 更新增强数据
python enhanced_updater.py --type all   # 所有增强数据
python enhanced_updater.py --type zhangting  # 涨停板
python enhanced_updater.py --type sentiment  # 市场情绪
```

### 定时更新

使用crontab设置自动更新：

```bash
# 方式1：交易时间自动更新（每15分钟检查）
*/15 9-16 * * 1-5 cd ~/a_stock_data_toolkit && python schedule_update.py --auto >> logs/cron.log 2>&1

# 方式2：收盘后强制更新
0 16 * * 1-5 cd ~/a_stock_data_toolkit && python updater.py >> logs/market.log 2>&1
0 16 30 * * 1-5 cd ~/a_stock_data_toolkit && python enhanced_updater.py >> logs/enhanced.log 2>&1
```

## 📈 分析功能详解

### 估值分析框架

```python
# 基本面投资框架
1. 壁垒分析 → 有壁垒才有护城河
2. 增速分析 → CAGR > 30%才有意义
3. PE消化 → 到30x合理估值需要几年
4. PEG校验 → PEG < 1 便宜, 1-1.5 合理, > 1.5 贵

# 计算指标
- PE消化时间 = log(当前PE/30) / log(1 + CAGR)
- PEG = 前向PE / (CAGR * 100)
- 30x PE是A股成长股的合理估值锚点
```

### 市场情绪分析

```python
# 市场情绪指标
- 涨停数量 > 100：市场过热
- 跌停数量 > 50：市场恐慌
- 龙虎榜数量：活跃度指标
- 同花顺热点：题材追踪

- 整体情绪判断
  - 乐观：强势板块 + 沪深300上涨
  - 悲观：弱势板块 + 大量跌停
  - 中性：结构性行情
```

### 板块轮动分析

```python
# 行业动量信号
- 前N日涨幅 × 上涨家数占比
- 排名前5：领涨板块
- 排名后3：领跌板块

# 产业链分析
- 新能源：锂矿→电池→新能源汽车
- 半导体：设计→制造→封装
- 产业链景气度传导
```

## 🔧 故障排查

### 常见问题

1. **mootdx连接失败**
   ```bash
   # 海外环境无法使用mootdx TCP
   python updater.py --no-tdx
   ```

2. **东财接口被封**
   ```python
   # 增大请求间隔
   EM_MIN_INTERVAL = 2.0  # 调到2-3秒
   ```

3. **数据为空**
   ```bash
   # 检查时间：非交易日可能无数据
   # 检查网络：部分API需要国内网络
   ```

4. **内存不足**
   ```bash
   # 限制更新股票数量
   python updater.py --type financials --codes 600519 000858
   ```

### 性能优化

- **数据清理**：定期运行 `python cleanup.py`
- **增量更新**：避免重复获取已保存数据
- **缓存机制**：北向资金自动缓存历史
- **批量处理**：使用增强API的批量功能

## 📊 示例输出

### 市场情绪报告

```
A股市场分析报告 - 2026-07-05
==========================================

市场概览
------------------------------------------
总股票数: 5000
上涨: 2500
下跌: 2000
涨停: 120
跌停: 30

估值分析
------------------------------------------
平均PE: 28.5x
PE分布:
- PE<15: 800 只
- 15-30: 2500 只
- PE>30: 1700 只

板块轮动
------------------------------------------
领涨板块: AI、新能源半导体、机器人
领跌板块: 银行、地产、煤炭

投资策略
------------------------------------------
市场情绪中性，结构性机会，注意板块轮动
```

### 股票估值分析

```
茅台(600519)估值分析
------------------------------------------
PE(TTM): 35.2x
PEG: 1.45
PE消化时间: 2.3年
营收增速: 18.5%
目标价: 180.2元
------------------------------------------
估值状态: 合理
推荐: 持有
```

## 🌟 高级功能

### 1. 数据导出

```python
# 导出市场数据
market_data = get_market_query().latest()
market_data.to_excel('market_20260705.xlsx')

# 导出行业分析
industry = get_industry_comparison()
industry.to_parquet('industry_analysis.parquet')
```

### 2. 自定义分析

```python
from analysis import ValuationAnalyzer, SectorAnalyzer

# 自定义估值筛选
analyzer = ValuationAnalyzer()
high_roe = analyzer.screen_high_roe_stocks(min_roe=20, min_revenue=50)

# 板块强度分析
sector_analyzer = SectorAnalyzer()
sector_strength = sector_analyzer.analyze_sector_strength('新能源')
```

### 3. 实时监控

```python
# 定时检查市场状态
while True:
    sentiment = market_sentiment_analysis()
    if sentiment['zt_count'] > 150:
        print("市场过热警告！")
    time.sleep(300)  # 5分钟检查一次
```

## 📞 技术支持

- 数据源说明：详见 [a-stock-data](https://github.com/simonlin1212/a-stock-data)
- 常见问题：查看 `logs/data_update.log`
- 依赖安装：`pip install -r requirements.txt`
- 网络要求：部分API需要国内网络环境

## 📄 许可证

MIT License - 开源免费，欢迎贡献！

---

**注意：** 本工具仅供学习研究使用，不构成投资建议。股市有风险，投资需谨慎。