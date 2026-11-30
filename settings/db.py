from typing import AsyncGenerator

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from settings.configs.app import db_settings

DATABASE_URL = db_settings.DATABASE_URL
engine = create_async_engine(
    DATABASE_URL,
    echo=False,
    pool_pre_ping=True,
)
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False,
    class_=AsyncSession,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def ping() -> bool:
    if not engine:
        return False
    try:
        async with engine.begin() as conn:
            await conn.execute(text("SELECT 1"))
        return True
    except SQLAlchemyError:
        return False


import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.category import Category
from schemas.category import CategoryCreate, CategoryRead, CategoryUpdate
from settings.db import get_db

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/categories", tags=["Categories"])
SessionDepend = Annotated[AsyncSession, Depends(get_db)]


@router.get("/", response_model=list[CategoryRead])
async def get_categories(session: SessionDepend):
    try:
        result = await session.execute(select(Category))
        return result.scalars().all()
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Failed to get categories")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get categories",
        ) from exc


@router.get("/{category_id}", response_model=CategoryRead)
async def get_category(category_id: int, session: SessionDepend):
    try:
        result = await session.execute(
            select(Category).where(Category.id == category_id)
        )
        category = result.scalars().first()
        if not category:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Category not found",
            )
        return category
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Failed to get category with id %s", category_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get category",
        ) from exc


@router.post("/", response_model=CategoryRead, status_code=status.HTTP_201_CREATED)
async def create_category(category_data: CategoryCreate, session: SessionDepend):
    try:
        new_category = Category(**category_data.model_dump())
        session.add(new_category)
        await session.commit()
        await session.refresh(new_category)
        return new_category
    except HTTPException:
        raise
    except Exception as exc:
        await session.rollback()
        logger.exception("Failed to create category")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create category",
        ) from exc


@router.put("/{category_id}", response_model=CategoryRead)
async def update_category(
    category_id: int,
    category_update: CategoryUpdate,
    session: SessionDepend,
):
    try:
        result = await session.execute(
            select(Category).where(Category.id == category_id)
        )
        existing_category = result.scalars().first()
        if not existing_category:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Category not found",
            )

        for field, value in category_update.model_dump(exclude_unset=True).items():
            setattr(existing_category, field, value)

        session.add(existing_category)
        await session.commit()
        await session.refresh(existing_category)
        return existing_category
    except HTTPException:
        raise
    except Exception as exc:
        await session.rollback()
        logger.exception("Failed to update category with id %s", category_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update category",
        ) from exc


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_category(category_id: int, session: SessionDepend):
    try:
        result = await session.execute(
            select(Category).where(Category.id == category_id)
        )
        existing_category = result.scalars().first()
        if not existing_category:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Category not found",
            )

        await session.delete(existing_category)
        await session.commit()
        return None
    except HTTPException:
        raise
    except Exception as exc:
        await session.rollback()
        logger.exception("Failed to delete category with id %s", category_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete category",
        ) from exc
