from fastapi import Request, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import asyncio
from firebase_admin import auth as firebase_auth
from firebase_admin import exceptions as firebase_exceptions
from app.firebase_auth import get_firebase_app
from motor.motor_asyncio import AsyncIOMotorDatabase
from app.database import get_db
from app.services import user_service

security = HTTPBearer()

async def get_verified_identity(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> dict:
    """Verify a Firebase ID token without creating/rebinding a Mongo account."""
    try:
        app = get_firebase_app()
    except RuntimeError:
        raise HTTPException(status_code=503, detail="Authentication is not configured") from None
    try:
        decoded = await asyncio.to_thread(
            firebase_auth.verify_id_token, credentials.credentials,
            app=app, check_revoked=True,
        )
    except (ValueError, firebase_exceptions.FirebaseError):
        raise HTTPException(status_code=401, detail="Invalid or expired authentication token") from None
    uid = decoded.get("uid") or decoded.get("sub")
    email = decoded.get("email", "")
    if not uid or not email:
        raise HTTPException(status_code=401, detail="Authentication requires an email identity")
    if decoded.get("email_verified") is not True:
        raise HTTPException(status_code=403, detail="Verify your email before signing in")
    return {"uid": uid, "email": email, "name": decoded.get("name", "")}


async def get_account_user(
    # Declared as a dependency rather than called inline so it sits in
    # FastAPI's graph, where it can be overridden (tests) and cached across
    # the several dependencies of one request.
    identity: dict = Depends(get_verified_identity),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    """Verified identity plus its MongoDB account, with no status check.

    For the handful of routes that must keep working while an account is
    gated: reading your own profile (so the app can tell you *why* you are
    stuck), redeeming an invite code, deleting the account, and signing out.
    Everything else wants get_current_user.
    """
    # Sync user to MongoDB
    user = await user_service.find_or_create_user(
        db, uid=identity["uid"], email=identity["email"], name=identity["name"]
    )

    return {
        "uid": identity["uid"],
        "email": identity["email"],
        "name": identity["name"],
        "role": user.get("role", "user"),
        "status": user_service.account_status(user),
    }


# Why each gated status is refused, in the words the app shows the person.
_BLOCKED_REASON = {
    user_service.STATUS_PENDING: (
        "This account needs an invite code before it can be used."
    ),
    user_service.STATUS_INACTIVE: (
        "This account has been deactivated. Contact an administrator."
    ),
}


async def get_current_user(
    user: dict = Depends(get_account_user),
) -> dict:
    """
    FastAPI dependency for a verified Firebase identity and active Mongo account.
    Also ensures the user exists in the local MongoDB.
    Returns a dict with 'uid' and 'email'.

    Anything other than an active account is refused here, which is what makes
    "inactive" mean something: every route that takes this dependency — which
    is every route that touches data — is closed to them at once.
    """
    status = user.get("status", user_service.STATUS_ACTIVE)
    if status != user_service.STATUS_ACTIVE:
        raise HTTPException(
            status_code=403,
            detail=_BLOCKED_REASON.get(status, "This account is not active."),
            # Lets the app route straight to the unblock screen instead of
            # pattern-matching on prose.
            headers={"X-Account-Status": status},
        )
    return user

async def get_admin_user(
    current_user: dict = Depends(get_current_user)
) -> dict:
    """Dependency that requires the current user to be an admin."""
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user
