import secrets
import time

from fastapi import APIRouter, Depends, HTTPException, Response, Cookie
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.db.session import get_session
from app.models.user import User
from app.schemas.user import LoginRequest, UserRead

router = APIRouter()

AUTH_SESSIONS = {}


# -----------------------------------
# 1. Login endpoint
# -----------------------------------

@router.post("/login", response_model=UserRead)
async def login(
    data: LoginRequest,
    response: Response,
    session: AsyncSession = Depends(get_session)
):

    # Find user in database
    result = await session.execute(
        select(User).where(User.email == data.email)
    )

    user = result.scalar_one_or_none()

    # Verify credentials
    if not user or user.password_hash != data.password:
        raise HTTPException(
            status_code=401,
            detail="Invalid credentials"
        )

    # Generate session ID
    session_id = secrets.token_urlsafe(32)

    # Store session in backend RAM
    AUTH_SESSIONS[session_id] = {
        "user_id": user.id,
        "expires_at": time.time() + 1800
    }

    # Send session ID to browser
    response.set_cookie(
        key="session_id",
        value=session_id,
        httponly=True,
        max_age=1800,
        samesite="lax",
        secure=False
    )

    return user


# -----------------------------------
# 2. Session validation
# -----------------------------------

async def get_current_user(
    session_id: str | None = Cookie(default=None),
    session: AsyncSession = Depends(get_session)
):

    # Check whether cookie exists
    if not session_id:
        raise HTTPException(
            status_code=401,
            detail="Please login first"
        )

    # Search session in backend RAM
    auth_session = AUTH_SESSIONS.get(session_id)

    if auth_session is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid session"
        )

    # Check session expiration
    if time.time() >= auth_session["expires_at"]:

        AUTH_SESSIONS.pop(session_id, None)

        raise HTTPException(
            status_code=401,
            detail="Session expired"
        )

    # Get user ID from authentication session
    user_id = auth_session["user_id"]

    # Fetch user from database
    user = await session.get(User, user_id)

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="User not found"
        )

    return user


# -----------------------------------
# 3. Get currently logged-in user
# -----------------------------------

@router.get("/me", response_model=UserRead)
async def get_me(
    current_user: User = Depends(get_current_user)
):

    return current_user

@router.post("/logout")
async def logout(
    response: Response,
    session_id: str | None = Cookie(default=None)
):

    # Delete session from backend RAM
    if session_id:
        AUTH_SESSIONS.pop(session_id, None)

    # Delete cookie from browser
    response.delete_cookie(
        key="session_id",
        path="/"
    )

    return {"message": "Logout successful"}