"""Run with --confcutdir=tests/offline to avoid the Mongo integration fixture."""
from unittest.mock import AsyncMock

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import settings
from app.routers import maintenance_router as maintenance


def test_maintenance_rejects_missing_wrong_and_unconfigured_secrets(monkeypatch):
    app = FastAPI()
    app.include_router(maintenance.router)
    client = TestClient(app)
    monkeypatch.setattr(settings, 'MAINTENANCE_SECRET', 'expected')
    assert client.post('/internal/maintenance').status_code == 403
    assert client.post('/internal/maintenance', headers={
        'X-Maintenance-Secret': 'wrong'
    }).status_code == 403
    monkeypatch.setattr(settings, 'MAINTENANCE_SECRET', '')
    assert client.post('/internal/maintenance').status_code == 403


def test_maintenance_runs_all_jobs_and_surfaces_failure(monkeypatch):
    app = FastAPI()
    app.include_router(maintenance.router)
    client = TestClient(app, raise_server_exceptions=False)
    db = object()
    monkeypatch.setattr(settings, 'MAINTENANCE_SECRET', 'expected')
    monkeypatch.setattr(maintenance, 'get_db', lambda: db)
    jobs = []
    for service, name in [
        (maintenance.card_service, 'send_due_reminders'),
        (maintenance.card_service, 'purge_old_reminder_logs'),
        (maintenance.recurring_service, 'post_due'),
    ]:
        mock = AsyncMock()
        monkeypatch.setattr(service, name, mock)
        jobs.append(mock)
    headers = {'X-Maintenance-Secret': 'expected'}
    assert client.post('/internal/maintenance', headers=headers).status_code == 200
    for job in jobs:
        job.assert_awaited_once_with(db)
    jobs[-1].side_effect = RuntimeError('database unavailable')
    assert client.post('/internal/maintenance', headers=headers).status_code == 500
