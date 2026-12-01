import logging
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.user import User
from settings.db import get_db
from utils.security import get_password_hash, security, verify_password

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["Authentication"])
SessionDep = Annotated[AsyncSession, Depends(get_db)]


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    first_name: str
    phone: Optional[str] = None


class UserResponse(BaseModel):
    id: int
    email: str
    first_name: str
    phone: Optional[str] = None
    is_active: bool
    role: str

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


@router.post(
    "/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED
)
async def register(payload: RegisterRequest, db: SessionDep):
    stmt = select(User).where(User.email == payload.email)
    existing = (await db.execute(stmt)).scalars().first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User with this email already exists",
        )

    user = User(
        email=payload.email,
        hashed_password=get_password_hash(payload.password),
        first_name=payload.first_name,
        phone=payload.phone,
        is_active=True,
        role="user",
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


@router.post("/login", response_model=TokenResponse)
async def login(
    db: SessionDep,
    credentials: OAuth2PasswordRequestForm = Depends(),
):
    stmt = select(User).where(User.email == credentials.username)
    user = (await db.execute(stmt)).scalars().first()

    if not user or not verify_password(credentials.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive",
        )

    access_token = security.create_access_token(
        uid=str(user.id),
        data={"role": user.role, "email": user.email},
    )
    return TokenResponse(access_token=access_token, token_type="bearer")
