# StockReview · 个人股票决策复盘系统 · 完整需求文档


## 一、项目定位

**一句话**：全栈个人股票复盘系统，记录选股预测与真实持仓，自动跟踪T+N走势，统计策略胜率。

**核心目标**：
- 把每日选股推荐（龙头预判、漏斗选股、自选观察）变成可量化追踪的数据
- 把真实持仓的买卖操作完整记录，自动计算盈亏
- 通过T+N回测验证策略命中率，持续优化选股能力
- 清仓后继续跟踪，判断"卖飞了"还是"卖对了"

---

## 二、核心功能模块

### 2.1 股票池（3个预测池）

| 池子 | 来源 | 说明 |
|------|------|------|
| 龙头池(leader) | 每日龙头预判策略v5.0 | 预判当日可能成为龙头的标的 |
| 漏斗池(funnel) | 每日漏斗选股v2.0 | 六层漏斗筛选的推荐标的 |
| 自选池(watch) | 手动添加 | 临时关注但未入池的标的 |

**每条记录包含**：
- 股票信息：代码、名称、入选日期、入选价格
- 预测信息：预测方向(看涨/看跌/震荡)、目标价、止损价、信心等级(1-5)
- 标签系统：四维信号标签（趋势/资金/板块/题材/外围）
- T+N跟踪：自动计算T+1/T+3/T+7/T+30收益率
- 命中判断：根据预测方向和实际收益自动判断 hit/miss/pending
- 状态：tracking(跟踪中) / closed(已结算)

### 2.2 持仓管理

**3个Tab**：
1. **当前持仓**：实时持仓列表，含移动加权成本、浮盈/浮亏、收益率
2. **交易流水**：所有买卖记录时间线
3. **清仓复盘**：已清仓股票的后续走势跟踪

**顶部4张统计卡片**：
- 总市值
- 总浮盈/浮亏
- 已实现盈亏
- 年化收益率

**核心逻辑**：
- 移动加权成本计算（多次买入自动加权平均）
- 卖出自动计算实现盈亏
- **清仓后继续跟踪**：卖出后仍记录T+7/T+30价格走势，自动判断"卖飞"（卖了还涨）或"卖对"（卖了跌了）

### 2.3 数据看板

**4张统计卡片**：
- 总资产
- 今日盈亏
- 累计胜率
- 跟踪中数量

**图表**：
- 策略×T+N胜率对比柱状图（龙头vs漏斗vs自选，各T+N周期命中率）
- 板块分组收益热力图
- 月度收益趋势折线图
- Top10/Bottom10收益排行
- 四维信号分析（哪个信号维度最有效）

### 2.4 复盘笔记

- **时间线视图**：按日期倒序展示复盘卡片
- **每张笔记**：日期、关联股票标签、标题、错误标签、正文内容
- **筛选功能**：按标签筛选、按股票筛选
- **Markdown编辑器**：支持富文本编辑
- **关联类型**：可关联到pool(股票池)、holding(持仓)、daily(每日复盘)

---

## 三、数据模型（4张表）

### 3.1 stock_pool（股票预测池）

```
id              INTEGER PRIMARY KEY
pool_type       TEXT        -- leader/funnel/watch
stock_code      TEXT        -- 股票代码
stock_name      TEXT        -- 股票名称
add_date        TEXT        -- 入选日期
add_price       REAL        -- 入选价格
predict_direction TEXT      -- up/down/shock
target_price    REAL        -- 目标价
stop_price      REAL        -- 止损价
confidence      INTEGER     -- 信心等级1-5
tags            TEXT        -- 标签(逗号分隔)
reason          TEXT        -- 入选理由
status          TEXT        -- tracking/closed
created_at      TEXT        -- 创建时间
```

### 3.2 price_track（价格跟踪）

```
id              INTEGER PRIMARY KEY
stock_code      TEXT        -- 股票代码
trade_date      TEXT        -- 交易日期
close_price     REAL        -- 收盘价
UNIQUE(stock_code, trade_date)
```

### 3.3 holding（持仓记录）

```
id              INTEGER PRIMARY KEY
stock_code      TEXT        -- 股票代码
stock_name      TEXT        -- 股票名称
action          TEXT        -- buy/sell
trade_date      TEXT        -- 交易日期
price           REAL        -- 成交价格
quantity        INTEGER     -- 成交数量
fee             REAL        -- 手续费
note            TEXT        -- 备注
created_at      TEXT        -- 创建时间
```

### 3.4 review_note（复盘笔记）

```
id              INTEGER PRIMARY KEY
ref_type        TEXT        -- pool/holding/daily
ref_id          INTEGER     -- 关联ID
note_date       TEXT        -- 笔记日期
title           TEXT        -- 标题
content         TEXT        -- 正文(Markdown)
error_tags      TEXT        -- 错误标签
created_at      TEXT        -- 创建时间
```

---

## 四、UI设计规范

### 4.1 设计体系
- **Material 3** 设计体系
- 主色：Deep Financial Blue (#1E40AF)
- 选中态：青色
- 盈利色：绿色 #10B981
- 亏损色：红色 #EF4444
- 字体：Inter + tabular-nums 数字对齐
- 卡片：白色背景 + 1px边框(#E2E8F0)，圆角4px
- 表格：sticky首列，header灰底(#F1F5F9)大写标签
- 时间线：左侧2px灰线+圆点节点

### 4.2 页面结构（7个页面，底部导航4入口）

**底部导航栏**：仪表盘 / 股票池 / 持仓 / 复盘

| 页面 | 对应设计稿 | 核心内容 |
|------|-----------|----------|
| 股票池页 | _1/screen.png | 顶部搜索+新增，3Tab切换(龙头/漏斗/自选)，表格含股票/入选日/入选价/现价/T+1/T+3/T+7/T+30/命中/信心/操作 |
| 仪表盘页 | _2/screen.png | 4卡片(总资产/今日盈亏/累计胜率/跟踪中) + 策略胜率柱状图 + Top5/Bottom5 |
| 持仓页 | _3/screen.png | 4卡片(总市值/浮盈/已实现盈亏/年化) + 3Tab(当前持仓/交易流水/清仓复盘) |
| 复盘页 | _4/screen.png | 搜索+标签筛选，时间线卡片(日期/股票标签/标题/错误标签/正文)，右下浮动新增按钮 |
| K线详情弹窗 | - | K线图+入选点标注+沪深300对比曲线 |
| 新增/编辑弹窗 | - | 股票池记录的新增和编辑表单 |
| 设置页 | - | 数据备份恢复/同步频率/手续费率配置 |

### 4.3 移动端优先
- 主要使用场景：手机查看
- 所有表格需响应式适配
- 操作按钮需触控友好

---

## 五、核心业务逻辑

### 5.1 T+N收益计算

```
T+N收益率 = (第N个交易日收盘价 - 入选价) / 入选价 × 100%

预测方向=up时：收益率>0为hit
预测方向=down时：收益率<0为hit
预测方向=shock时：|收益率|<3%为hit
```

### 5.2 命中判断

```
is_hit(direction, return_rate):
  if direction == "up":    return hit if return_rate > 0
  if direction == "down":  return hit if return_rate < 0
  if direction == "shock": return hit if abs(return_rate) < 3%
  else: pending
```

### 5.3 移动加权成本

```
每次买入：new_cost = (old_cost × old_qty + price × qty) / (old_qty + qty)
卖出实现盈亏：profit = (sell_price - current_cost) × sell_qty - fee
```

### 5.4 清仓后跟踪

```
清仓后：
- 仍继续拉取该股票T+7/T+30的价格
- 计算清仓后走势：
  - 清仓价后继续涨 → 标记"卖飞"
  - 清仓价后下跌 → 标记"卖对"
- 在清仓复盘Tab中展示
```

---

## 六、行情数据源

| 方案 | 状态 | 说明 |
|------|------|------|
| 东方财富/AKShare | ✅ 推荐 | 免费，Python库底层调东财公开接口 |
| 腾讯财经API | ✅ 备用 | 已在多个脚本中使用 |
| 东财Choice官方API | ❌ 排除 | 机构付费，年费几千起 |

**数据同步策略**：
- 每日收盘后自动同步当日所有持仓+股票池的收盘价
- 写入price_track表
- 新增股票池记录时自动回填历史价格

---

## 七、技术栈

### 7.1 原始需求技术栈（最终目标）
- **后端**：Python 3.10+ / FastAPI / SQLAlchemy / SQLite
- **前端**：Vue3 + Vite + Element Plus + ECharts
- **部署**：uvicorn启动后端 + npm run dev启动前端，本地单机运行

### 7.2 当前扣子Web适配方案（过渡方案）
- **运行时**：Node.js单进程（扣子Web环境限制）
- **数据库**：node:sqlite（/tmp可写目录或内存模式）
- **前端**：原生JS（无构建步骤）
- **限制**：只读文件系统，npm install 20分钟超时

---

## 八、种子数据
用户后续添加


