import json
from unittest.mock import Mock

import pytest

from app import firebase_auth
from app.config import settings


def test_mismatched_firebase_project_is_rejected_before_initialization(monkeypatch):
    monkeypatch.setattr(firebase_auth.firebase_admin, 'get_app', Mock(side_effect=ValueError()))
    monkeypatch.setattr(settings, 'FIREBASE_PROJECT_ID', 'splitllm')
    monkeypatch.setattr(settings, 'FIREBASE_SERVICE_ACCOUNT_KEY', json.dumps({'project_id': 'other-app'}))
    init = Mock()
    monkeypatch.setattr(firebase_auth.firebase_admin, 'initialize_app', init)
    with pytest.raises(RuntimeError, match='configuration is invalid'):
        firebase_auth.get_firebase_app()
    init.assert_not_called()


def test_existing_firebase_app_is_reused(monkeypatch):
    app = object()
    monkeypatch.setattr(firebase_auth.firebase_admin, 'get_app', lambda name: app)
    assert firebase_auth.get_firebase_app() is app
