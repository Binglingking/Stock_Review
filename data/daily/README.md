# StockReview 数据同步方案

## 架构

```
D:\mimocode\
├── daily_sync.py              ← ⭐ 核心脚本：一键同步所有数据
├── sync_to_platform.py        ← 补充工具：处理临时JSON文件
├── data\
│   ├── master\                ← 主数据（小布维护）
│   │   ├── holdings.json      ← 持仓交易流水（全量历史）
│   │   ├── stock_pool.json    ← 股票池（漏斗选股/观察/龙头）
│   │   └── sync_state.json    ← 同步状态（自动生成）
│   └── daily\                 ← 临时数据/手动导入
│       ├── pool_YYYYMMDD.json
│       ├── holding_YYYYMMDD.json
│       ├── price_YYYYMMDD.json
│       └── done\              ← 已同步归档
```

## 日常使用

### 每日收盘后一键同步
```bash
python D:\mimocode\daily_sync.py
```
自动执行：
1. 读取持仓+股票池主数据
2. 从腾讯财经获取最新收盘价
3. 增量推送到 StockReview 平台
4. 记录同步状态，下次不重复推

### 首次全量同步
```bash
python D:\mimocode\daily_sync.py --full
```

### 指定日期
```bash
python D:\mimocode\daily_sync.py --date 20260629
```

### 试运行（不写入）
```bash
python D:\mimocode\daily_sync.py --dry-run
```

## 前提条件
- StockReview 后端运行在 http://localhost:8000
- 后端包含 `POST /api/v1/sync/batch` 批量导入接口
- Python 3.x（仅依赖标准库，无需 pip install）

## 数据更新
持仓和股票池主数据由小布维护更新，每次交易或选股变动后同步修改对应 JSON 文件。
收盘价通过腾讯财经API自动获取，无需手动维护。
