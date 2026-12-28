"""Authenticated scheduler entry point; never expose through the public Worker."""
import secrets

from fastapi import APIRouter, Header, HTTPException

from app.config import settings
from app.database import get_db
from app.services import card_service, recurring_service

router = APIRouter()


@router.post('/internal/maintenance')
async def run_maintenance(x_maintenance_secret: str = Header(default='')):
    expected = settings.MAINTENANCE_SECRET
    if not expected or not secrets.compare_digest(
        x_maintenance_secret.encode(), expected.encode()
    ):
        raise HTTPException(status_code=403, detail='Forbidden')
    db = get_db()
    await card_service.send_due_reminders(db)
    await card_service.purge_old_reminder_logs(db)
    await recurring_service.post_due(db)
    return {'status': 'complete'}
