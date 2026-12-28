from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from app import auth


@pytest.mark.asyncio
async def test_verified_firebase_identity_uses_sdk_revocation_check(monkeypatch):
    app = object()
    monkeypatch.setattr(auth, 'get_firebase_app', lambda: app)
    verify = Mock(return_value={
        'uid': 'firebase-uid', 'email': 'person@example.com',
        'email_verified': True, 'name': 'Person',
    })
    monkeypatch.setattr(auth.firebase_auth, 'verify_id_token', verify)
    result = await auth.get_verified_identity(HTTPAuthorizationCredentials(
        scheme='Bearer', credentials='firebase-id-token'))
    assert result == {'uid': 'firebase-uid', 'email': 'person@example.com', 'name': 'Person'}
    verify.assert_called_once_with('firebase-id-token', app=app, check_revoked=True)


@pytest.mark.asyncio
async def test_invalid_token_error_does_not_expose_token_or_provider_body(monkeypatch):
    monkeypatch.setattr(auth, 'get_firebase_app', lambda: object())
    monkeypatch.setattr(auth.firebase_auth, 'verify_id_token', Mock(side_effect=ValueError('private-token')))
    with pytest.raises(HTTPException) as error:
        await auth.get_verified_identity(HTTPAuthorizationCredentials(scheme='Bearer', credentials='private-token'))
    assert error.value.status_code == 401
    assert 'private-token' not in error.value.detail


@pytest.mark.asyncio
async def test_unverified_email_cannot_claim_an_existing_account(monkeypatch):
    monkeypatch.setattr(auth, 'get_firebase_app', lambda: object())
    monkeypatch.setattr(auth.firebase_auth, 'verify_id_token', Mock(return_value={
        'uid': 'attacker', 'email': 'person@example.com', 'email_verified': False,
    }))
    with pytest.raises(HTTPException) as error:
        await auth.get_verified_identity(HTTPAuthorizationCredentials(scheme='Bearer', credentials='token'))
    assert error.value.status_code == 403


@pytest.mark.asyncio
async def test_missing_admin_configuration_is_unavailable_not_invalid_identity(monkeypatch):
    def missing():
        raise RuntimeError('private-credential')
    monkeypatch.setattr(auth, 'get_firebase_app', missing)
    with pytest.raises(HTTPException) as error:
        await auth.get_verified_identity(HTTPAuthorizationCredentials(scheme='Bearer', credentials='token'))
    assert error.value.status_code == 503
    assert 'private-credential' not in error.value.detail
