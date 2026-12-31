from typing import Optional

from fastapi import APIRouter, Body, Depends
from sqlalchemy.orm import Session

from app.responses import ok
from app.routers.deps import get_db
from app.schemas import DatasetResetIn
from app.services import dataset_service
from app.services.crud import commit
from engine.datasets import list_datasets

router = APIRouter(prefix="/dataset", tags=["dataset"])


@router.get("/list")
def datasets():
    return ok(list_datasets())


@router.get("/active")
def active(db: Session = Depends(get_db)):
    return ok({"dataset": dataset_service.active_dataset(db)})


@router.post("/reset")
def reset(body: Optional[DatasetResetIn] = Body(None), db: Session = Depends(get_db)):
    body = body or DatasetResetIn()
    try:
        info = dataset_service.load_dataset(db, body.dataset)
        commit(db)
    except Exception:
        db.rollback()
        raise
    return ok(info)
