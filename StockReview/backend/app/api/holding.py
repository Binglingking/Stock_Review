from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.holding import HoldingCreate, HoldingUpdate, HoldingResponse, CurrentHolding, ClosedPosition, HoldingSummary
from app.services import holding as holding_service
from app.services.holding import HoldingValidationError

router = APIRouter()


def _validation_to_400(e: HoldingValidationError):
    return HTTPException(status_code=400, detail=str(e))


@router.get("", response_model=list[HoldingResponse])
def list_all(db: Session = Depends(get_db)):
    return holding_service.get_all_holdings(db)


@router.get("/current", response_model=list[CurrentHolding])
def current_holdings(db: Session = Depends(get_db)):
    return holding_service.get_current_holdings(db)


@router.get("/closed", response_model=list[ClosedPosition])
def closed_positions(db: Session = Depends(get_db)):
    return holding_service.get_closed_positions(db)


@router.get("/summary", response_model=HoldingSummary)
def summary(db: Session = Depends(get_db)):
    return holding_service.get_holding_summary(db)


@router.post("", response_model=HoldingResponse)
def create(data: HoldingCreate, db: Session = Depends(get_db)):
    try:
        return holding_service.create_holding(db, data)
    except HoldingValidationError as e:
        raise _validation_to_400(e)


@router.put("/{holding_id}", response_model=HoldingResponse)
def update(holding_id: int, data: HoldingUpdate, db: Session = Depends(get_db)):
    try:
        result = holding_service.update_holding(db, holding_id, data)
    except HoldingValidationError as e:
        raise _validation_to_400(e)
    if not result:
        raise HTTPException(status_code=404, detail="Holding record not found")
    return result


@router.delete("/{holding_id}")
def delete(holding_id: int, db: Session = Depends(get_db)):
    if not holding_service.delete_holding(db, holding_id):
        raise HTTPException(status_code=404, detail="Holding record not found")
    return {"ok": True}
