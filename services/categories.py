from typing import Annotated

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.category import Category
from schemas.category import CategoryCreate, CategoryUpdate
from settings.db import get_db


class CategoryService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_all(self) -> list[Category]:
        result = await self.db.execute(select(Category))
        return list(result.scalars().all())

    async def get_by_id(self, category_id: int) -> Category | None:
        result = await self.db.execute(
            select(Category).where(Category.id == category_id)
        )
        return result.scalars().first()

    async def create(self, data: CategoryCreate) -> Category:
        new_category = Category(**data.model_dump())
        self.db.add(new_category)
        await self.db.commit()
        await self.db.refresh(new_category)
        return new_category

    async def update(
        self,
        category_id: int,
        data: CategoryUpdate,
    ) -> Category | None:
        existing_category = await self.get_by_id(category_id=category_id)
        if not existing_category:
            return None

        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(existing_category, field, value)

        self.db.add(existing_category)
        await self.db.commit()
        await self.db.refresh(existing_category)
        return existing_category

    async def delete(self, category_id: int) -> bool:
        existing_category = await self.get_by_id(category_id=category_id)
        if not existing_category:
            return False

        await self.db.delete(existing_category)
        await self.db.commit()
        return True


async def get_category_service(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CategoryService:
    return CategoryService(db=db)
