from typing import List
from fastapi import APIRouter,status,HTTPException,Depends
from sqlalchemy.orm import selectinload
from sqlmodel import select
from ..rate_limiter import rate_limiter
from ..logger_config import logger
from .cart import clear_cart
from ..models import Cart,User,Order,OrderItem,OrderBase,OrderResponse,OrderStatus,CartItem,OrderUpdateForAdmin
from ..database import DATABASE_DEPENDENCY
from ..dependencies import CURRENT_ADMIN,CURRENT_USER




router = APIRouter(
    prefix="/order",
    tags=["Order"],
)



@router.post("/checkout",response_model=OrderResponse,status_code=status.HTTP_200_OK,dependencies=[Depends(rate_limiter(10,60))])
async def checkout(db:DATABASE_DEPENDENCY,order_info:OrderBase,user:CURRENT_USER):
    users_cart = (await db.execute(select(Cart).options(selectinload(Cart.items).selectinload(CartItem.product)).where(Cart.user_id == user.id))).scalar_one_or_none()
    if not users_cart or not users_cart.items:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="Cart is empty")
    new_order = Order(
        user_id=user.id,
        total_amount=0,
        shipping_address=order_info.shipping_address,
        status=OrderStatus.pending,
    )
    db.add(new_order)
    await db.flush()
    total = 0
    for users_cart_item in users_cart.items:
        if users_cart_item.product.stock >= users_cart_item.quantity:
            users_cart_item.product.stock -= users_cart_item.quantity
            subtotal = (users_cart_item.product.price * users_cart_item.quantity)
            total += subtotal
            new_order_item = OrderItem(
                order_id=new_order.id,
                product_id=users_cart_item.product.id,
                product_name=users_cart_item.product.name,
                quantity=users_cart_item.quantity,
                product_price=users_cart_item.product.price,
                sub_total=subtotal,
            )
            db.add(new_order_item)
        else:
            logger.info(f"Order place cancelled due to low stock of product {users_cart_item.product.name}"
                        f"\nRequired Quantity:{order_info.quantity}\nAvailable Quantity:{users_cart_item.quantity}")
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail=f"Not enough stock for {users_cart_item.product.name}")

    new_order.total_amount = total
    await clear_cart(db,users_cart)
    await db.commit()
    order_result = await db.execute(
        select(Order)
        .options(selectinload(Order.order_items))
        .where(Order.id == new_order.id)
    )
    order = order_result.scalar_one_or_none()
    logger.info(f"Order: {users_cart.id} was checkout by {user.username}[{user.id}] and the order id is {order.id}")
    return new_order


@router.get("/myorders",response_model=List[OrderResponse],status_code=status.HTTP_200_OK,dependencies=[Depends(rate_limiter(30,60))])
async def get_my_orders(user:CURRENT_USER,db:DATABASE_DEPENDENCY):
    orders = (await db.execute(select(Order).options(selectinload(Order.order_items)).where(Order.user_id == user.id))).scalars().all()
    if not orders:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="No Orders Yet")
    return (orders)


@router.get("/allorders",response_model=List[OrderResponse],status_code=status.HTTP_200_OK,dependencies=[Depends(rate_limiter(20,60))])
async def get_all_orders(db:DATABASE_DEPENDENCY,admin:CURRENT_ADMIN):
    all_orders = (await db.execute(select(Order).options(selectinload(Order.order_items)))).scalars().all()
    if not all_orders:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="No Orders Yet")
    return (all_orders)

@router.get("/{order_id}",response_model=OrderResponse,status_code=status.HTTP_200_OK,dependencies=[Depends(rate_limiter(20,60))])
async def get_order(order_id:str,db:DATABASE_DEPENDENCY,user:CURRENT_USER):
    order = (await db.execute(select(Order).options(selectinload(Order.order_items)).where(Order.id == order_id,Order.user_id==user.id))).scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="Order Not Found")
    return order



@router.patch("/{order_id}/status",response_model=OrderResponse,status_code=status.HTTP_200_OK,dependencies=[Depends(rate_limiter(10,60))])
async def change_status(order_id:str,db:DATABASE_DEPENDENCY,admin:CURRENT_ADMIN,order_data : OrderUpdateForAdmin):
    order = (await db.execute(select(Order).options(selectinload(Order.order_items)).where(Order.id == order_id))).scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="Order Not Found")
    order.status = order_data.status
    await db.commit()
    await db.refresh(order)
    logger.info(f"Order: {order.id} was updated status to {order_data.status} by {user.username}[{user.id}]")
    return order