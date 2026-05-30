from fastapi import APIRouter,status,Depends,HTTPException
from typing import List,Annotated
from sqlalchemy.exc import DBAPIError
from sqlmodel import select
from ..rate_limiter import rate_limiter
from ..logger_config import logger
from ..database import DATABASE_DEPENDENCY
from ..dependencies import CURRENT_ADMIN,CURRENT_USER
from ..dependencies import get_current_active_user
from ..models import Product,ProductResponse,ProductUpdate,ProductCreate,User
from uuid import UUID

router = APIRouter(
    tags=["Products"],
    prefix="/products",
)

@router.get("/", response_model=List[ProductResponse],status_code=status.HTTP_200_OK,dependencies=[Depends(rate_limiter(30,60))])
async def get_products(db:DATABASE_DEPENDENCY):
    products_result =await db.execute(select(Product).where(Product.is_published==True))
    products = products_result.scalars().all()
    return products

@router.get("/{product_id}",response_model=ProductResponse,status_code=status.HTTP_200_OK,dependencies=[Depends(rate_limiter(20,60))])
async def get_product(product_id:str,db:DATABASE_DEPENDENCY):
    try:
        single_product_result =await db.execute(select(Product).where(Product.id==product_id,Product.is_published==True))
        single_product = single_product_result.scalar()
        print(single_product)
        if single_product:
            return single_product

        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="Product not found")
    except HTTPException:
        raise
    except  DBAPIError:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Invalid Product ID format")

@router.post("/",response_model=ProductResponse,status_code=status.HTTP_201_CREATED,dependencies=[Depends(rate_limiter(10,60))])
async def create_products(db:DATABASE_DEPENDENCY,product:ProductCreate,admin:CURRENT_ADMIN):
    product = Product(**product.model_dump())
    db.add(product)
    await db.commit()
    await db.refresh(product)
    logger.info(f"Product {product.name}[{product.id}] created by {admin.username}[{admin.id}]")
    return product

@router.put("/{product_id}",response_model=ProductResponse,status_code=status.HTTP_200_OK,dependencies=[Depends(rate_limiter(10,60))])
async def update_product(product_id:UUID,product:ProductUpdate,db:DATABASE_DEPENDENCY,admin:CURRENT_ADMIN):
    try:
        existing_product_result = await db.execute(select(Product).where(Product.id==product_id))
        existing_product = existing_product_result.scalar_one_or_none()
        if existing_product:
            for key, value in product.model_dump().items():
                if value is not None:
                    setattr(existing_product,key,value)
            await db.commit()
            await db.refresh(existing_product)
            logger.info(f"Product {product.name}[{product.id}] updated by {admin.username}[{admin.id}]")
            return existing_product
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="Product not found")
    except HTTPException:
        raise
    except DBAPIError:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Invalid Product ID format")

@router.delete("/{product_id}",status_code=status.HTTP_204_NO_CONTENT,dependencies=[Depends(rate_limiter(10,60))])
async def delete_product(product_id:str,db:DATABASE_DEPENDENCY,admin:CURRENT_ADMIN):
    try:
        product_result = await db.execute(select(Product).where(Product.id==product_id))
        product = product_result.scalar_one_or_none()
        if product:
            await db.delete(product)
            await db.commit()
            logger.info(f"Product {product.name}[{product.id}] deleted by {admin.username}[{admin.id}]")
            return True
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="Product not found")
    except HTTPException:
        raise
    except DBAPIError:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Invalid Product ID format")