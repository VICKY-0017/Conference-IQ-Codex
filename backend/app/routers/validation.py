from typing import Optional

from fastapi import APIRouter, Body, Depends
from sqlalchemy.orm import Session

from app.responses import ok
from app.routers.deps import get_db
from app.schemas import ValidateIn
from app.services import schedule_service as svc
from validator import CHECKS

router = APIRouter(prefix="/validation", tags=["validation"])


@router.post("/run")
def run_validation(body: Optional[ValidateIn] = Body(None), db: Session = Depends(get_db)):
    body = body or ValidateIn()
    assignments = [a.model_dump() for a in body.assignments] if body.assignments is not None else None
    return ok(svc.validate(db, assignments, body.run_id))


@router.get("/checks")
def list_checks():
    return ok([{"code": c, "name": n, "description": d} for c, n, d in CHECKS])
