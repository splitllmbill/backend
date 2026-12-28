"""Hosting cutover must not mutate the existing database at startup."""
from unittest.mock import AsyncMock, MagicMock

import pytest

from app import database
from app.config import settings


@pytest.mark.asyncio
async def test_cutover_connects_and_pings_without_initializing(monkeypatch):
    client = MagicMock()
    client.admin.command = AsyncMock()
    seed = AsyncMock()
    monkeypatch.setattr(database, 'AsyncIOMotorClient', lambda *a, **kw: client)
    monkeypatch.setattr(database, '_seed_database', seed)
    monkeypatch.setattr(settings, 'INITIALIZE_DATABASE', False)
    monkeypatch.setattr(database, '_client', None)
    monkeypatch.setattr(database, '_db', None)

    await database.connect_to_mongo()

    client.admin.command.assert_awaited_once_with('ping')
    seed.assert_not_awaited()
    client.__getitem__.return_value.assert_not_called()
