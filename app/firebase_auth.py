"""Lazy Firebase Admin setup, following movies-tracker's server-side pattern."""
import base64
import json
import threading

import firebase_admin
from firebase_admin import credentials

from app.config import settings

_lock = threading.Lock()
_app_name = 'splitllm'


def get_firebase_app():
    with _lock:
        try:
            return firebase_admin.get_app(_app_name)
        except ValueError:
            pass
        raw = settings.FIREBASE_SERVICE_ACCOUNT_KEY.strip()
        if not settings.FIREBASE_PROJECT_ID or not raw:
            raise RuntimeError('Firebase Admin is not configured')
        try:
            info = json.loads(raw if raw.startswith('{') else base64.b64decode(raw, validate=True))
            if not isinstance(info, dict):
                raise ValueError('Expected credential object')
            if info.get('project_id') != settings.FIREBASE_PROJECT_ID:
                raise ValueError('Project mismatch')
            credential = credentials.Certificate(info)
        except (ValueError, TypeError, KeyError):
            raise RuntimeError('Firebase Admin credential configuration is invalid') from None
        return firebase_admin.initialize_app(
            credential, {'projectId': settings.FIREBASE_PROJECT_ID}, name=_app_name,
        )
