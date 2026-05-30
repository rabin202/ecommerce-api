from fastapi import APIRouter,status,HTTPException,Depends
from typing import List
from ..rate_limiter import rate_limiter
from sqlalchemy.exc import DBAPIError
from ..dependencies import CURRENT_ADMIN,CURRENT_USER
from sqlmodel import select
from ..database import DATABASE_DEPENDENCY
from ..models import CategoryResponse,Category,CategoryCreate,CategoryUpdate
from ..logger_config import logger


router = APIRouter(
    prefix="/categories",
    tags=["Categories"],
)

@router.get("/",response_model=List[CategoryResponse],status_code=status.HTTP_200_OK,dependencies=[Depends(rate_limiter(30,60))])
async def get_categories(db:DATABASE_DEPENDENCY):
    categories_result = await db.execute(select(Category).order_by(Category.id))
    categories = categories_result.scalars().all()
    return categories

@router.post("/",response_model=CategoryResponse,status_code=status.HTTP_201_CREATED,dependencies=[Depends(rate_limiter(10,60))])
async def create_category(db:DATABASE_DEPENDENCY,category_create:CategoryCreate,admin:CURRENT_ADMIN):
    category = Category(**category_create.model_dump())
    db.add(category)
    await db.commit()
    await db.refresh(category)
    logger.info(f"Category: {category.name} created by {admin.username} [{admin.id}]")
    return category
    return category

@router.get("/{category_id}",response_model=CategoryResponse,status_code=status.HTTP_200_OK,dependencies=[Depends(rate_limiter(30,60))])
async def get_category(category_id:str,db:DATABASE_DEPENDENCY):
    try:
        category_result = await db.execute(select(Category).where(Category.id == category_id))
        category = category_result.scalar()
        if category:
            return category
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="Category not found")
    except HTTPException:
        raise
    except DBAPIError:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Invalid Category ID format")

@router.put("/{category_id}",response_model=CategoryResponse,status_code=status.HTTP_200_OK,dependencies=[Depends(rate_limiter(10,60))])
async def update_category(category_id:str,category_update:CategoryUpdate,db:DATABASE_DEPENDENCY,admin:CURRENT_ADMIN):
    try:
        category_result = await db.execute(select(Category).where(Category.id == category_id))
        category = category_result.scalar_one_or_none()
        if category:
            for key, value in category_update.model_dump(exclude_unset=True).items():
                if key=="name":
                    existing_category = await db.execute(select(Category).where(Category.name == value))
                    category_exists = existing_category.scalar_one_or_none()
                    if category_exists:
                        raise HTTPException(status_code=status.HTTP_409_CONFLICT,detail="Category already exists")
                setattr(category, key, value)
            await db.commit()
            await db.refresh(category)
            logger.info(f"Category: {category.name}[{category.id}] updated by {admin.username} [{admin.id}]")
            return category
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="Category not found")
    except HTTPException:
        raise
    except DBAPIError:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Invalid Category ID format")

@router.delete("/{category_id}",status_code=status.HTTP_204_NO_CONTENT,dependencies=[Depends(rate_limiter(10,60))])
async def delete_category(category_id:str,db:DATABASE_DEPENDENCY,admin:CURRENT_ADMIN):
    try:
        category_result = await db.execute(select(Category).where(Category.id == category_id))
        category = category_result.scalar_one_or_none()
        if not category:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="Category not found")
        await db.delete(category)
        await db.commit()
        logger.info(f"Category: {category.name} [{category.id}] deleted by {admin.username} [{admin.id}]")
    except HTTPException:
        raise
    except DBAPIError:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Invalid Category ID format")

