"""AI 助手（NL2Action）：自然语言 → 意图+参数 → 操作提案 → 用户确认 → 执行。

- LLM 模式：配置 llm_base_url/api_key/model 后走 OpenAI 兼容接口（返回结构化 JSON）
- 降级模式：未配置 LLM 时用关键词规则引擎识别意图（功能不缺失，仅自然语言理解能力下降）
- 安全机制：AI 不直接写库，一律返回「提案卡」，由用户确认后 execute() 执行
"""

import json
import re
import urllib.request
from datetime import datetime
from sqlalchemy.orm import Session
from app.services.settings_service import _read_settings
from app.services import strategy as strategy_service, batch_import as batch_service

# ==================== 配置 ====================
def llm_config() -> dict:
    s = _read_settings()
    return {
        "provider": s.get("llm_provider", ""),
        "base_url": s.get("llm_base_url", "").rstrip("/"),
        "api_key": s.get("llm_api_key", ""),
        "model": s.get("llm_model", ""),
    }


def llm_enabled() -> bool:
    cfg = llm_config()
    return bool(cfg["base_url"] and cfg["api_key"] and cfg["model"])


def llm_chat(system: str, user: str, max_tokens: int = 400) -> str | None:
    """通用 LLM 对话（供 AI 评语等场景），失败返回 None。"""
    if not llm_enabled():
        return None
    cfg = llm_config()
    url = f"{cfg['base_url']}/chat/completions"
    payload = {
        "model": cfg["model"],
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": 0.5,
        "max_tokens": max_tokens,
    }
    req = urllib.request.Request(
        url, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {cfg['api_key']}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"].strip()
    except Exception:
        return None


# ==================== 关键词规则引擎（降级模式） ====================
_INTENT_PATTERNS = [
    ("create_strategy", r"新建策略|创建策略|加个策略|新策略|整个策略"),
    ("batch_import_pool", r"批量导入|导入股票|入池|导入.*股票池|批量加"),
    ("get_report", r"日报|复盘报告|今日复盘"),
    ("change_status", r"停用|暂停|启用|归档|删除策略"),
    ("run_strategy", r"跑一下|触发.*策略|筛选一下"),
    ("ask_rule", r"止损|止盈|仓位|规则|铁律"),
]


def _extract_strategy_name(text: str) -> str | None:
    m = re.search(r"策略[:：]?\s*[「『\"']?([^「」\"'，。,\s:：]{1,20})", text)
    if m:
        return m.group(1).strip()
    return None


def _extract_pct(text: str, keyword: str) -> float | None:
    m = re.search(rf"{keyword}[为是]?\s*(-?\d+(?:\.\d+)?)\s*%?", text)
    return float(m.group(1)) if m else None


def _keyword_parse(text: str, db: Session) -> dict:
    """关键词意图识别 → {intent, params, proposal}。"""
    for intent, pattern in _INTENT_PATTERNS:
        if re.search(pattern, text):
            return _build_proposal(intent, text, db)
    return {"intent": "unknown", "params": {}, "proposal": "我没理解你的意思。可尝试：新建策略 / 批量导入 / 查日报 / 停用策略X / 止损规则怎么算？",
            "requires_confirm": False}


# ==================== 提案构建 ====================
def _build_proposal(intent: str, text: str, db: Session) -> dict:
    if intent == "create_strategy":
        name = _extract_strategy_name(text) or "未命名策略"
        risk = {}
        stop = _extract_pct(text, "止损")
        if stop is not None:
            risk["stop_loss_pct"] = stop
        take = _extract_pct(text, "止盈")
        if take is not None:
            risk["take_profit"] = {"enable_pct": take}
        pos = _extract_pct(text, "仓位")
        if pos is not None:
            risk["max_position_pct"] = pos
        return {
            "intent": intent,
            "params": {"name": name, "risk": risk},
            "proposal": f"将创建自定义策略「{name}」" +
                        (f"（止损 {stop}% ｜ 止盈 {take}% ｜ 仓位 {pos}%）" if risk else "（草稿，可后续编辑条件集）"),
            "requires_confirm": True,
        }
    if intent == "batch_import_pool":
        # 文本冒号/换行后的部分作为数据
        m = re.split(r"[:：\n]", text, maxsplit=1)
        data_text = m[1] if len(m) > 1 else text
        parsed = batch_service.parse_batch_text(data_text)
        n = len(parsed["records"])
        return {
            "intent": intent,
            "params": {"text": data_text},
            "proposal": f"将批量导入 {n} 条到股票池（解析错误 {len(parsed['errors'])} 条）",
            "requires_confirm": n > 0,
            "preview": {"records": parsed["records"][:5], "total": n, "errors": parsed["errors"][:3]},
        }
    if intent == "get_report":
        return {"intent": intent, "params": {},
                "proposal": "将打开今日复盘日报", "requires_confirm": False}
    if intent == "change_status":
        name = _extract_strategy_name(text)
        if not name:
            return {"intent": "unknown", "params": {}, "proposal": "请指明策略名，如：停用策略「涨停隔夜」",
                    "requires_confirm": False}
        action = "停用" if "停用" in text or "暂停" in text else ("启用" if "启用" in text else "归档")
        status = {"停用": "paused", "启用": "active", "归档": "archived"}[action]
        return {"intent": intent, "params": {"name": name, "status": status},
                "proposal": f"将{action}策略「{name}」", "requires_confirm": True}
    if intent == "run_strategy":
        name = _extract_strategy_name(text)
        return {"intent": intent, "params": {"name": name or ""},
                "proposal": f"将手动触发策略「{name or '全部 active'}」" + ("（M3 已支持登记执行）" if name else ""),
                "requires_confirm": True}
    if intent == "ask_rule":
        return {"intent": intent, "params": {},
                "proposal": ("主线卖出纪律：止损 -8% 强制止损；移动止盈浮盈>15% 启用，止盈线 = max(成本×1.1, 最高×0.93, 5日均线)；"
                             "最短持有 3 日；单股仓位 ≤40%。短线铁律：总仓 ≤20%，单票 ≤10%，低开≥3% 无条件止损，连亏 2 笔当日停手。"),
                "requires_confirm": False}
    return {"intent": "unknown", "params": {}, "proposal": "无法识别的指令", "requires_confirm": False}


# ==================== LLM 模式 ====================
_LLM_SYSTEM_PROMPT = """你是 StockReview 投资复盘平台的 AI 助手，负责把用户自然语言指令转为结构化 JSON。
只能输出 JSON，格式：
{"intent": "create_strategy|batch_import_pool|get_report|change_status|run_strategy|ask_rule|unknown",
 "params": {...}, "proposal": "给用户看的一句话摘要"}
规则：
- create_strategy: params 含 name；可选 risk{stop_loss_pct, take_profit:{enable_pct}, max_position_pct}
- batch_import_pool: params 含 text（用户输入中股票数据部分）
- change_status: params 含 name 和 status(draft/active/paused/archived/deleted)
- run_strategy: params 含 name
- get_report/ask_rule: params 为空
- unknown: 无法识别时返回"""


def _llm_parse(text: str, db: Session) -> dict:
    cfg = llm_config()
    url = f"{cfg['base_url']}/chat/completions"
    messages = [
        {"role": "system", "content": _LLM_SYSTEM_PROMPT},
        {"role": "user", "content": text},
    ]
    payload = {"model": cfg["model"], "messages": messages, "temperature": 0.1}

    def _post(body: dict):
        req = urllib.request.Request(
            url, data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {cfg['api_key']}"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))

    data = None
    try:
        # 优先尝试 JSON 模式；若模型不支持 response_format 则去掉重试
        data = _post({**payload, "response_format": {"type": "json_object"}})
    except urllib.error.HTTPError as e:
        if e.code in (400, 422):
            try:
                data = _post(payload)
            except Exception:
                return {"intent": "unknown", "params": {}, "proposal": "LLM 调用失败，请检查 key/模型配置",
                        "requires_confirm": False}
        else:
            return {"intent": "unknown", "params": {}, "proposal": f"LLM 调用失败（HTTP {e.code}），请检查 API Key",
                    "requires_confirm": False}
    except Exception as e:
        return {"intent": "unknown", "params": {}, "proposal": f"LLM 调用失败（{e}）",
                "requires_confirm": False}

    try:
        content = data["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        if parsed.get("intent") in ("create_strategy", "batch_import_pool", "get_report",
                                    "change_status", "run_strategy", "ask_rule", "unknown"):
            parsed.setdefault("requires_confirm", parsed["intent"] != "unknown")
            return parsed
    except (KeyError, ValueError, TypeError):
        return {"intent": "unknown", "params": {}, "proposal": "LLM 返回格式异常，已降级处理",
                "requires_confirm": False}
    return {"intent": "unknown", "params": {}, "proposal": "LLM 返回格式异常", "requires_confirm": False}


def parse_intent(text: str, db: Session) -> dict:
    """入口：LLM 可用走 LLM，否则关键词引擎。"""
    if llm_enabled():
        result = _llm_parse(text, db)
        if result["intent"] != "unknown":
            return result
    return _keyword_parse(text, db)


# ==================== 执行 ====================
def execute(intent: str, params: dict, db: Session) -> dict:
    """确认后执行。返回 {ok, message, data?}。"""
    if intent == "create_strategy":
        name = params.get("name") or "未命名策略"
        s = strategy_service.create_custom_strategy(db, {
            "name": name, "system": "custom", "category": "buy",
            "risk": params.get("risk") or {},
            "description": f"AI 助手创建（{datetime.now().strftime('%Y-%m-%d %H:%M')}）",
        })
        return {"ok": True, "message": f"已创建策略「{s.name}」（草稿），可在策略页补充条件集", "data": strategy_service.to_dict(s)}

    if intent == "batch_import_pool":
        text = params.get("text", "")
        parsed = batch_service.parse_batch_text(text)
        if not parsed["records"]:
            return {"ok": False, "message": "没有解析到有效记录"}
        preview = batch_service.preview_pool_records(parsed["records"])
        result = batch_service.commit_pool_records(db, preview["valid"])
        return {"ok": True,
                "message": f"导入 {result['imported']} 条到股票池，拒绝 {len(preview['rejected'])} 条"
                           + (f"，失败 {len(result['errors'])} 条" if result["errors"] else ""),
                "data": result}

    if intent == "get_report":
        from app.services import review_engine
        result = review_engine.generate_and_save(db)
        return {"ok": True, "message": "今日复盘日报已生成", "data": {"report_date": result["report"]["report_date"]}}

    if intent == "change_status":
        name, status = params.get("name", ""), params.get("status", "")
        strategies = strategy_service.list_strategies(db)
        hit = next((s for s in strategies if s["name"] == name or s["template_key"] == name), None)
        if not hit:
            return {"ok": False, "message": f"未找到策略「{name}」"}
        updated = strategy_service.set_status(db, hit["id"], status)
        return {"ok": True, "message": f"策略「{name}」已切换为 {updated.status}", "data": strategy_service.to_dict(updated)}

    if intent == "run_strategy":
        name = params.get("name", "")
        strategies = strategy_service.list_strategies(db, status="active")
        hit = next((s for s in strategies if s["name"] == name or s["template_key"] == name), None)
        if not hit:
            return {"ok": False, "message": "未找到 active 策略，或筛选引擎未接入（M3 后期）"}
        return {"ok": True, "message": f"策略「{hit['name']}」手动触发已登记"}

    if intent == "ask_rule":
        return {"ok": True, "message": "规则说明如上", "data": _build_proposal("ask_rule", "", db)["proposal"]}

    return {"ok": False, "message": "无法执行该意图"}
