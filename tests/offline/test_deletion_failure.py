from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.config import settings
from app.services import user_service


@pytest.mark.asyncio
async def test_auth_deletion_failure_leaves_account_retryable(monkeypatch):
    db = AsyncMock()
    db.users.find_one.return_value = {'_id': 'existing-user'}
    monkeypatch.setattr(settings, 'REQUIRE_AUTH_DELETION', True)
    remove_auth = AsyncMock(return_value=False)
    monkeypatch.setattr(user_service, '_delete_supabase_auth_user', remove_auth)
    with pytest.raises(HTTPException) as error:
        await user_service.delete_user_account(db, 'auth-uid')
    assert error.value.status_code == 503
    remove_auth.assert_awaited_once_with('auth-uid')
    db.expense.delete_many.assert_not_awaited()
    db.users.replace_one.assert_not_awaited()
