from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.responses import ok
from app.routers.deps import get_db, get_settings_dep
from app.schemas import CompareIn, GenerateIn
from app.services import schedule_service as svc
from app.services.serializers import run_out

router = APIRouter(prefix="/schedule", tags=["schedule"])


@router.post("/generate")
def generate(body: GenerateIn, db: Session = Depends(get_db), settings=Depends(get_settings_dep)):
    return ok(svc.generate(db, settings, body.algorithm, body.apply, body.time_limit_s, body.node_limit))


@router.post("/compare")
def compare(body: CompareIn, db: Session = Depends(get_db), settings=Depends(get_settings_dep)):
    return ok(svc.compare(db, settings, body.time_limit_s, body.node_limit))


@router.get("/runs")
def list_runs(limit: int = Query(50, ge=1, le=500), db: Session = Depends(get_db)):
    return ok(svc.list_runs(db, limit))


@router.get("/runs/{run_id}")
def get_run(run_id: int, db: Session = Depends(get_db)):
    return ok(run_out(svc.get_run(db, run_id), include_assignments=True))


@router.post("/runs/{run_id}/apply")
def apply_run(run_id: int, db: Session = Depends(get_db)):
    return ok(svc.apply_run(db, run_id))


@router.get("/current")
def current(db: Session = Depends(get_db)):
    return ok(svc.current(db))


@router.post("/clear")
def clear(db: Session = Depends(get_db)):
    svc.clear_schedule(db)
    return ok({"cleared": True})
