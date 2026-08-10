from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.strategy import (
    StrategyCreate, StrategyUpdate, StrategyStatusChange, StrategyResponse, ValidationResponse,
)
from app.services import strategy as strategy_service

router = APIRouter()


@router.get("", response_model=list[StrategyResponse])
def list_strategies(
    system: str = Query(None),
    category: str = Query(None),
    status: str = Query(None),
    source: str = Query(None),
    db: Session = Depends(get_db),
):
    return strategy_service.list_strategies(db, system, category, status, source)


@router.get("/presets")
def list_presets(db: Session = Depends(get_db)):
    """模板库：全部预设模板（含已启用/归档状态）。"""
    return strategy_service.list_strategies(db, source="preset")


@router.post("", response_model=StrategyResponse)
def create_strategy(data: StrategyCreate, db: Session = Depends(get_db)):
    try:
        s = strategy_service.create_custom_strategy(db, data.model_dump())
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return strategy_service.to_dict(s)


@router.put("/{strategy_id}", response_model=StrategyResponse)
def update_strategy(strategy_id: int, data: StrategyUpdate, db: Session = Depends(get_db)):
    s = strategy_service.update_strategy(db, strategy_id, data.model_dump(exclude_unset=True))
    if not s:
        raise HTTPException(status_code=404, detail="Strategy not found")
    return strategy_service.to_dict(s)


@router.post("/{strategy_id}/status", response_model=StrategyResponse)
def change_status(strategy_id: int, data: StrategyStatusChange, db: Session = Depends(get_db)):
    try:
        s = strategy_service.set_status(db, strategy_id, data.status)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not s:
        raise HTTPException(status_code=404, detail="Strategy not found")
    return strategy_service.to_dict(s)


@router.delete("/{strategy_id}")
def delete_strategy(strategy_id: int, db: Session = Depends(get_db)):
    """删除策略：仅 custom 可物理删除；preset 走归档。"""
    s = strategy_service.get_strategy(db, strategy_id)
    if not s:
        raise HTTPException(status_code=404, detail="Strategy not found")
    if s.source == "preset":
        raise HTTPException(status_code=400, detail="预设模板不可删除，请使用归档")
    strategy_service.delete_physical(db, strategy_id)
    return {"ok": True}


@router.post("/{strategy_id}/run")
def run_strategy(strategy_id: int, db: Session = Depends(get_db)):
    """手动一键触发策略（M1 先登记执行记录；筛选引擎在 M3 接入）。"""
    s = strategy_service.get_strategy(db, strategy_id)
    if not s:
        raise HTTPException(status_code=404, detail="Strategy not found")
    if s.status != "active":
        raise HTTPException(status_code=400, detail="仅 active 状态策略可手动触发")
    # 执行记录表（占位）：M3 筛选引擎接入后填充候选结果
    return {"ok": True, "strategy_id": strategy_id, "name": s.name,
            "note": "手动触发已登记，筛选引擎将在 M3 接入"}


@router.get("/validation-summary")
def validation_summary(system: str = Query(None), status: str = Query(None), db: Session = Depends(get_db)):
    """验证看板：全部策略双口径指标汇总。"""
    return strategy_service.get_validation_summary(db, system, status)


@router.get("/{strategy_id}/validation", response_model=ValidationResponse)
def get_validation(strategy_id: int, db: Session = Depends(get_db)):
    if not strategy_service.get_strategy(db, strategy_id):
        raise HTTPException(status_code=404, detail="Strategy not found")
    return strategy_service.get_validation(db, strategy_id)


@router.get("/{strategy_id}", response_model=StrategyResponse)
def get_strategy(strategy_id: int, db: Session = Depends(get_db)):
    s = strategy_service.get_strategy(db, strategy_id)
    if not s:
        raise HTTPException(status_code=404, detail="Strategy not found")
    return strategy_service.to_dict(s)
