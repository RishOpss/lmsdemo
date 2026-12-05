from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.core.security import hash_password
from app.db.session import get_session
from app.models.user import User
from app.schemas.user import UserCreate, UserRead
from app.api.v1.endpoints.auth import get_current_user

router = APIRouter()


@router.get("/", response_model=list[UserRead])
async def read_users(session: AsyncSession = Depends(get_session), current_user: User = Depends(get_current_user)):
    #Authorization check: Only admin users can access this endpoint
    if current_user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to access this resource."
        )
    result = await session.execute(select(User))
    return result.scalars().all()

@router.post("/users", response_model=UserRead, status_code=201)
async def create_user(
    user: UserCreate,
    session: AsyncSession = Depends(get_session)
):
    new_user = User(
        username=user.username,
        email=user.email,
        phone_number=user.phone_number,
        password_hash=hash_password(user.password),
        role=user.role
    )

    session.add(new_user)
    await session.commit()
    await session.refresh(new_user)

    return UserRead.model_validate(new_user)