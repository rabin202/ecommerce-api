from fastapi import APIRouter,status,HTTPException,Depends
from sqlalchemy import true
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select
from sqlalchemy.orm import selectinload
from uuid import UUID
from ..rate_limiter import rate_limiter
from ..logger_config import logger
from ..dependencies import CURRENT_USER,CURRENT_ADMIN
from ..database import DATABASE_DEPENDENCY
from ..models import Cart, User, CartCreate, CartUpdate, CartResponse, CartItemBase, Product, CartItem, ProductBase, \
    CartItemUpdate




router = APIRouter(
    prefix="/cart",
    tags=["Cart"],
)


async def clear_cart(db:AsyncSession,users_cart:Cart):
    for item in users_cart.items:
        await db.delete(item)
    users_cart.total=0



async def check_cart(user:User,db:AsyncSession):
    check_cart_result = await db.execute(select(Cart).where(Cart.user_id == user.id).options(selectinload(Cart.items)))
    cart = check_cart_result.scalar_one_or_none()
    if not cart:
        new_cart = Cart(
            user_id=user.id
        )
        db.add(new_cart)
        await db.commit()
        logger.info(f"Cart: {cart.id} was created by {user.username}[{user.id}]")
        new_cart = (await db.execute(select(Cart).options(selectinload(Cart.items)).where(Cart.user_id == user.id)).scalar_one_or_none())
        # await db.refresh(new_cart,options[selectinload(Cart.items)])
        return new_cart
    logger.info(f"Cart: {cart.id} was accessed by {user.username}[{user.id}]")
    return cart

async def recalculate_cart_total(db:AsyncSession,cart_id):
    items = (await db.execute(select(CartItem).where(CartItem.cart_id == cart_id))).scalars().all()
    cart = (await db.execute(select(Cart).where(Cart.id == cart_id))).scalar()
    total = 0.0
    for item in items:
        product = (await db.execute(select(Product).where(Product.id == item.product_id))).scalar()
        total += product.price * item.quantity

    cart.total = total
    db.add(cart)


@router.get("/",dependencies=[Depends(rate_limiter(30,60))],response_model=CartResponse,status_code=status.HTTP_200_OK)
async def get_cart(user:CURRENT_USER,db:DATABASE_DEPENDENCY):
    cart = await check_cart(user,db)
    return cart

@router.post("/",response_model=CartResponse,status_code=status.HTTP_201_CREATED,dependencies=[Depends(rate_limiter(30,60))])
async def create_cart(user:CURRENT_USER,db:DATABASE_DEPENDENCY):
    new_cart = await check_cart(user,db)
    return new_cart


@router.post("/additem",dependencies=[Depends(rate_limiter(30,60))],response_model=CartResponse,status_code=status.HTTP_201_CREATED)
async def add_item_to_cart(user:CURRENT_USER,db:DATABASE_DEPENDENCY,item_info:CartItemBase):
    product_query = await db.execute(select(Product).where(Product.id == item_info.product_id))
    product = product_query.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="Product not found")
    if not (product.stock >= item_info.quantity):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,detail="Not enough stock")

    new_cart = await check_cart(user,db)
    product_exits_result = await db.execute(select(CartItem).where(CartItem.product_id == product.id,CartItem.cart_id==new_cart.id))
    existing_product = product_exits_result.scalar_one_or_none()
    if  existing_product:
        existing_product.quantity += item_info.quantity
        db.add(existing_product)
    else:
        subtotal = product.price * item_info.quantity
        new_item = CartItem(
            product_id=product.id,
            cart_id=new_cart.id,
            quantity=item_info.quantity,
            sub_total=subtotal
        )
        db.add(new_item)
    await recalculate_cart_total(db,cart_id=new_cart.id)
    await db.commit()
    logger.info(f"CartItem: {cart_item.id} was added to cart {new_cart.id} by {user.username}[{user.id}]")
    await db.refresh(new_cart)
    get_cart = (await db.execute(select(Cart).options(selectinload(Cart.items)).where(Cart.id==new_cart.id))).scalar_one_or_none()
    return get_cart



@router.put("/items/{item_id}",dependencies=[Depends(rate_limiter(30,60))],response_model=CartItem,status_code=status.HTTP_200_OK)
async def update_item_in_cart(user:CURRENT_USER,item_id:str,item_info:CartItemUpdate,db:DATABASE_DEPENDENCY):
    existing_item_result = await db.execute(select(CartItem).where(CartItem.id == item_id))
    existing_item = existing_item_result.scalar_one_or_none()
    if not existing_item or user.cart.id != existing_item.cart.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="Item not found")

    product = (await db.execute(select(Product).where(Product.id == existing_item.product_id))).scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="Product not found")
    if product.stock<item_info.quantity:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,detail="Not enough stock")
    existing_item.quantity=item_info.quantity
    existing_item.sub_total = product.price * item_info.quantity
    db.add(existing_item)
    await recalculate_cart_total(db,cart_id=existing_item.cart_id)
    await db.commit()
    await db.refresh(existing_item)
    logger.info(f"CartItem: {existing_item.id} was updated in cart [{new_cart.id}] by {user.username}[{user.id}]")
    return existing_item


@router.delete("/items/{item_id}",dependencies=[Depends(rate_limiter(30,60))],status_code=status.HTTP_204_NO_CONTENT)
async def delete_cart_item(item_id:str,user:CURRENT_USER,db:DATABASE_DEPENDENCY):
    cart_item_result = await db.execute(select(CartItem).where(CartItem.id == item_id,CartItem.cart_id==user.cart.id))
    cart_item = cart_item_result.scalar_one_or_none()
    if cart_item:
        await db.delete(cart_item)
        await recalculate_cart_total(db,cart_id=cart_item.cart_id)
        await db.commit()
        logger.info(f"CartItem: {cart_item.id} was deleted in cart [{cart_item.id}]by {user.username}[{user.id}]")
        return
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="Item not found")


@router.get("/clear-cart",dependencies=[Depends(rate_limiter(30,60))],response_model=CartResponse,status_code=status.HTTP_200_OK)
async def clear_the_cart(db:DATABASE_DEPENDENCY,user:CURRENT_USER):
    cart = (await db.execute(select(Cart).options(selectinload(Cart.items)).where(Cart.user_id == user.id))).scalar_one_or_none()
    if cart:
        await clear_cart(db,cart)
        await db.commit()
        cart = (await db.execute(select(Cart).options(selectinload(Cart.items)).where(Cart.user_id == user.id))).scalar_one_or_none()
        logger.info(f"Cart: {cart.id} was cleared by {user.username}[{user.id}]")
        return cart
    else:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="Cart not found")
