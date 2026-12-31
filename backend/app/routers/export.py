from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse, Response
from sqlalchemy.orm import Session

from app.routers.deps import get_db
from app.services import export_service

router = APIRouter(prefix="/export", tags=["export"])


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")


@router.get("/csv")
def export_csv(db: Session = Depends(get_db)):
    body = export_service.export_csv(db)
    return Response(content=body, media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="conferenceiq-schedule-{_stamp()}.csv"'})


@router.get("/json")
def export_json(db: Session = Depends(get_db)):
    """Raw JSON document (not wrapped in the API envelope) so the download is the schedule itself."""
    return JSONResponse(content=export_service.export_json(db),
                        headers={"Content-Disposition": f'attachment; filename="conferenceiq-schedule-{_stamp()}.json"'})
