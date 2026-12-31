from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.responses import ok
from app.routers.deps import get_db
from app.services import analytics_service

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/summary")
def summary(db: Session = Depends(get_db)):
    return ok(analytics_service.summary(db))
