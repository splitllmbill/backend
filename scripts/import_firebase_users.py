"""Explicit UID-preserving import. Dry-run by default; never prints user data."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def read_users(path):
    users = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(users, list):
        raise ValueError('Input must be a list of exported auth users')
    seen_uids, seen_emails = set(), set()
    for user in users:
        uid, email = user.get('uid'), user.get('email')
        if not isinstance(uid, str) or not 1 <= len(uid) <= 128:
            raise ValueError('Every record needs a valid original uid')
        if not isinstance(email, str) or '@' not in email:
            raise ValueError('Every record needs an email')
        if uid in seen_uids or email.lower() in seen_emails:
            raise ValueError('Duplicate uid or email in export')
        if not isinstance(user.get('emailVerified'), bool):
            raise ValueError('Explicit emailVerified boolean is required')
        seen_uids.add(uid)
        seen_emails.add(email.lower())
    return users


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('export_file')
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    users = read_users(args.export_file)
    if not args.apply:
        print(f'Validated {len(users)} records. Dry run: no Firebase calls or writes.')
        return
    from firebase_admin import auth
    from app.firebase_auth import get_firebase_app
    app = get_firebase_app()
    pending = []
    # Validate every conflict before importing any batch.
    for user in users:
        try:
            existing = auth.get_user(user['uid'], app=app)
        except auth.UserNotFoundError:
            existing = None
        if existing:
            if (existing.email or '').lower() != user['email'].lower():
                raise RuntimeError('Target UID conflict; no import performed')
            continue
        try:
            auth.get_user_by_email(user['email'], app=app)
        except auth.UserNotFoundError:
            pass
        else:
            raise RuntimeError('Target email already has a different UID; no import performed')
        pending.append(auth.ImportUserRecord(
            uid=user['uid'], email=user['email'],
            display_name=user.get('displayName'), email_verified=user['emailVerified'],
        ))
    for index in range(0, len(pending), 1000):
        result = auth.import_users(pending[index:index + 1000], app=app)
        if result.failure_count:
            raise RuntimeError('Import batch had failures. Review Firebase before retrying; do not change UIDs.')
    print(f'Imported {len(pending)} records; retained existing matching UIDs.')


if __name__ == '__main__':
    main()
