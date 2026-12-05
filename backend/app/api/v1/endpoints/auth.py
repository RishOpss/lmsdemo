import secrets
import time

from fastapi import APIRouter, Depends, HTTPException, Response , status ,Cookie
# from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.db.session import get_session
from app.models.user import User
from app.schemas.user import LoginRequest,UserRead

router = APIRouter()

AUTH_SESSIONS = {}

@router.post("/login", response_model=UserRead)
async def login(
    data:LoginRequest,
    response:Response,
    session: AsyncSession = Depends(get_session)
):
    result = await session.execute(select(User).where(User.email == data.email))
    user = result.scalar_one_or_none()
    if not user or user.password_hash != data.password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    session_id = secrets.token_hex(16)
    AUTH_SESSIONS[session_id] = {
        "user_id": user.id,
        "expires_at": time.time() + 1800  # Session expires in 1 hour
    }
    # Set the session ID in the response cookies
    
    response.set_cookie(key="session_id", value=session_id, httponly=True, max_age=1800)
    
    return user

# 2 . Session Validation

async def get_current_user(session_id: str | None = Cookie(default=None), session: AsyncSession = Depends(get_session)):
    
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
    if session_id in AUTH_SESSIONS:
        AUTH_SESSIONS.pop(session_id, None)
        response.delete_cookie(key="session_id")
        return {"message": "Logged out successfully"}
    else:
        raise HTTPException(
            status_code=401,
            detail="Invalid session"
        )