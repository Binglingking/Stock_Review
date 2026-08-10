"""预设策略模板库：布布《选股复盘规则完整版》两大体系的结构化定义。

T1-T7 = 主线持仓体系（mainline）
S0-S4 = 短线战术模块（tactical）

模板是数据不是代码：seed_presets() 幂等落库，用户可复制改造为自定义策略。
"""

PRESET_TEMPLATES = [
    # ==================== 主线持仓体系（mainline） ====================
    {
        "template_key": "T1",
        "name": "龙头预判",
        "system": "mainline",
        "category": "buy",
        "description": "每日早盘前预判当日可能成为龙头的标的。四大买入形态：飞龙在天（突破新高回踩5/10日线企稳二次放量）、龙回头（连板后首次回调到20日线附近缩量止跌）、涨停回调低吸（涨停次日回调到涨停价下方3-5%缩量企稳）、屠龙刀（跌停后超跌反弹首根阳线站上5日线）",
        "conditions": {
            "filters": [
                {"field": "board", "op": "in", "value": ["60", "00"]},
                {"field": "pattern", "op": "in", "value": ["飞龙在天", "龙回头", "涨停回调低吸", "屠龙刀"]}
            ],
            "logic": "and"
        },
        "risk": {},
        "schedule": "daily_morning",
    },
    {
        "template_key": "T2",
        "name": "漏斗选股",
        "system": "mainline",
        "category": "buy",
        "description": "每日盘后六层筛选：①基本面过滤（剔除ST/亏损/退市风险）②外围否决+板块四维分析 ③趋势+资金共振（必须同时存在）④共振级别判定（强/中/弱）⑤估值确认（PE/PB合理区间）⑥止盈绑定（买入时同步设止盈止损）",
        "conditions": {
            "filters": [
                {"field": "basic", "op": "not_in", "value": ["ST", "亏损", "退市风险"]},
                {"field": "trend_capital", "op": "both", "value": True},
                {"field": "resonance", "op": "in", "value": ["strong", "medium", "weak"]},
                {"field": "valuation", "op": "in_range", "value": {"pe": "reasonable", "pb": "reasonable"}}
            ],
            "logic": "and"
        },
        "risk": {},
        "schedule": "daily_close",
    },
    {
        "template_key": "T3",
        "name": "自选观察",
        "system": "mainline",
        "category": "buy",
        "description": "手动添加临时关注标的，无自动规则，用于跟踪尚未入池的标的",
        "conditions": {"filters": [], "logic": "and"},
        "risk": {},
        "schedule": "manual",
    },
    {
        "template_key": "T4",
        "name": "四维信号评估",
        "system": "mainline",
        "category": "review",
        "description": "每标的从趋势/资金/板块/题材四维度打分（✅强/⚠️中/❌弱）。权重：资金>趋势>板块>题材；资金维一票否决（资金❌直接淘汰）。共振级别：🔴强共振(3-4维✅)=直接推荐；🟡中共振(2维✅)=需竞价确认；🟢弱共振(≤1维✅)=淘汰",
        "conditions": {
            "dimensions": [
                {"dim": "capital", "weight": 4, "veto": True},
                {"dim": "trend", "weight": 3, "veto": False},
                {"dim": "sector", "weight": 2, "veto": False},
                {"dim": "theme", "weight": 1, "veto": False}
            ],
            "resonance": {
                "strong": {"min_strong_dims": 3, "action": "direct_recommend"},
                "medium": {"min_strong_dims": 2, "action": "auction_confirm"},
                "weak": {"min_strong_dims": 1, "action": "reject"}
            }
        },
        "risk": {},
        "schedule": "manual",
    },
    {
        "template_key": "T5",
        "name": "主线卖出纪律",
        "system": "mainline",
        "category": "sell",
        "description": "实盘纪律：浮亏-8%强制止损；移动止盈浮盈>15%启用，止盈线=Max(成本×1.1, 最高价×0.93, 5日均线)；最短持有3个交易日（除非触止损）；清仓后继续跟踪判断卖飞/卖对",
        "conditions": {"filters": [], "logic": "and"},
        "risk": {
            "stop_loss_pct": -8,
            "take_profit": {"enable_pct": 15, "formula": "max(cost*1.1, high*0.93, ma5)"},
            "max_position_pct": 40,
            "min_hold_days": 3,
            "track_after_close": True
        },
        "schedule": "daily_close",
    },
    {
        "template_key": "T6",
        "name": "命中判断",
        "system": "mainline",
        "category": "review",
        "description": "看涨(up)：收益率>0→hit；看跌(down)：收益率<0→hit；震荡(shock)：|收益率|<3%→hit。模拟盘 T+1/T+3/T+7/T+30 四周期全追踪",
        "conditions": {
            "hit_rules": {
                "up": "ret > 0",
                "down": "ret < 0",
                "shock": "abs(ret) < 3"
            },
            "tn_periods": [1, 3, 7, 30]
        },
        "risk": {},
        "schedule": "daily_close",
    },
    {
        "template_key": "T7",
        "name": "复盘反哺",
        "system": "mainline",
        "category": "review",
        "description": "每日复盘 + 策略反哺6维度：①共振级别 ②四维维度 ③板块类型 ④外围条件 ⑤买入形态 ⑥持仓周期",
        "conditions": {
            "dimensions_6": ["共振级别", "四维维度", "板块类型", "外围条件", "买入形态", "持仓周期"]
        },
        "risk": {},
        "schedule": "daily_close",
    },
    # ==================== 短线战术模块（tactical） ====================
    {
        "template_key": "S0",
        "name": "短线铁律",
        "system": "tactical",
        "category": "risk",
        "description": "全局约束，所有短线策略生效：仅主板(60/00)，严禁创业板/科创板/北交所/ST；总短线仓≤20%，单票≤10%；低开≥3%无条件止损；连亏2笔当日停手",
        "conditions": {"filters": [], "logic": "and"},
        "risk": {
            "board_rule": "60/00 only",
            "max_total_position_pct": 20,
            "max_single_position_pct": 10,
            "stop_loss_low_open_pct": -3,
            "stop_trading_on_consecutive_losses": 2
        },
        "schedule": "manual",
    },
    {
        "template_key": "S1",
        "name": "涨停隔夜",
        "system": "tactical",
        "category": "buy",
        "description": "14:00筛选器自动扫描（主板+市值≤100亿+成交≥5000万+换手≥1%+涨停/倍量活跃+形态识别）→14:30人工确认→14:40环境复核→14:40-14:57挂单。次日卖出：高开≥2%不破均价线等9:45冲高卖；高开跌破开盘价3分钟收不回直接卖；平开翻红持有到10:00冲高卖；低开≥1.5%+板块弱反抽不过昨收止损；低开≥3%无条件止损；10点仍无盈利清仓。原则：隔夜赚情绪溢价，没溢价就撤",
        "conditions": {
            "filters": [
                {"field": "board", "op": "in", "value": ["60", "00"]},
                {"field": "market_cap", "op": "lte", "value": 100},
                {"field": "amount", "op": "gte", "value": 50000000},
                {"field": "turnover", "op": "gte", "value": 1},
                {"field": "pattern", "op": "in", "value": ["涨停", "倍量活跃"]}
            ],
            "logic": "and",
            "sell_rules": {
                "high_open_gte_2pct_hold_avg": "9:45冲高卖",
                "high_open_break_open_3min": "直接卖",
                "flat_open_turn_red": "持有到10:00冲高卖",
                "low_open_1.5pct_weak_sector": "反抽不过昨收止损",
                "low_open_gte_3pct": "无条件止损",
                "no_profit_by_10am": "清仓"
            }
        },
        "risk": {
            "max_single_position_pct": 10,
            "stop_loss_low_open_pct": -3
        },
        "schedule": "14:00",
    },
    {
        "template_key": "S2",
        "name": "趋势尾盘",
        "system": "tactical",
        "category": "buy",
        "description": "待开启：条件为策略A（涨停隔夜）跑2周胜率≥60%。逻辑：买主线板块涨幅3-7%+尾盘站稳均价线+主力净流入",
        "conditions": {
            "enable_after": {"strategy": "S1", "weeks": 2, "win_rate_gte": 60},
            "filters": [
                {"field": "sector_gain", "op": "range", "value": [3, 7]},
                {"field": "tail_above_vwap", "op": "eq", "value": True},
                {"field": "main_net_inflow", "op": "eq", "value": True}
            ],
            "logic": "and"
        },
        "risk": {"max_single_position_pct": 10},
        "schedule": "14:45",
    },
    {
        "template_key": "S3",
        "name": "盘前环境打分",
        "system": "tactical",
        "category": "environment",
        "description": "9:15前环境打分：5项指标（指数/量能/情绪/主线/资金）各1分。≥4分正常执行；3分半仓；≤2分空仓",
        "conditions": {
            "metrics": ["指数", "量能", "情绪", "主线", "资金"],
            "score_rules": {"full": 4, "half": 3, "empty": 2}
        },
        "risk": {},
        "schedule": "9:15",
    },
    {
        "template_key": "S4",
        "name": "风控清单",
        "system": "tactical",
        "category": "risk",
        "description": "不做清单：连续大涨尾盘直线拉升；无板块配合独立异动；高位放量长上影；成交<3亿冷门股；ST/爆雷/问询股；大盘破均线缩量反弹",
        "conditions": {
            "filters": [
                {"field": "avoid", "op": "in", "value": [
                    "连续大涨尾盘直线拉升", "无板块配合独立异动", "高位放量长上影",
                    "成交<3亿冷门股", "ST/爆雷/问询股", "大盘破均线缩量反弹"
                ]}
            ],
            "logic": "and"
        },
        "risk": {},
        "schedule": "manual",
    },
]
