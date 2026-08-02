from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.services.ticket_service import TicketService

router = APIRouter(
    prefix="/incidents",
    tags=["Incidents"]
)

service = TicketService()


@router.get("/")
def get_incidents(
    db: Session = Depends(get_db)
):
    return service.get_incidents(db)