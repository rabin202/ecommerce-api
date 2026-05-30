from datetime import datetime, UTC
from enum import Enum
from typing import Optional, List
from uuid import UUID,uuid4
from sqlalchemy.orm import declared_attr

from sqlmodel import SQLModel, Field, Column, DateTime, Relationship
from sqlalchemy import Enum as SQLEnum
from pydantic import EmailStr


class Role(str, Enum):
    admin = "admin"
    user = "user"


#UUID MIXIN
class UUIDMixin(SQLModel):
    id: Optional[UUID] = Field(
        default_factory=uuid4,
        primary_key=True)


#TIMESTAMP MIXIN
class TimestampMixin:
    @declared_attr
    def created_at(cls):
        return Column(
            DateTime(timezone=True),
            nullable=False,
            default=lambda: datetime.now(UTC)
        )

    @declared_attr
    def updated_at(cls):
        return Column(
            DateTime(timezone=True),
            nullable=False,
            default=lambda: datetime.now(UTC),
            onupdate=lambda: datetime.now(UTC)
        )


#USER MODEL AND SCHEMAS
class UserBase(SQLModel):
    username: str = Field(min_length=1, max_length=50,unique=True)
    email: EmailStr = Field(unique=True)
    full_name: str

class User(UserBase,UUIDMixin,TimestampMixin, table=True):
    __tablename__ = 'users'
    is_active: bool = Field(default=True)
    hashed_password: str
    role : Role =Field(default=Role.user,sa_column=Column(SQLEnum(Role,name="user_role")))
    cart : Optional["Cart"]= Relationship(back_populates="user")
    orders: list["Order"] = Relationship(
        back_populates="user"
    )

class UserCreate(UserBase):
    password: str

class UserResponse(UserBase):
   is_active: bool
   role: Role
   created_at: datetime

class UserUpdate(SQLModel):
    username: Optional[str] = None
    email: Optional[EmailStr] = None
    full_name: Optional[str] = None


#JWT_TOKEN SCHEMAS
class Token(SQLModel):
    access_token: str
    token_type: str

class TokenData(SQLModel):
    email: Optional[EmailStr]= None


#PRODUCT SCHEMAS AND MODEL
class ProductBase(SQLModel):
    name: str
    price: float
    stock: int
    description: Optional[str] = None
    category_id : Optional[UUID]= Field(default=None,foreign_key='categories.id')
    is_published: Optional[bool] = False

class Product(ProductBase,UUIDMixin,TimestampMixin,table=True):
    __tablename__ = 'products'
    category: Optional["Category"]= Relationship(back_populates="products")
    cart_items: List["CartItem"] = Relationship(back_populates="product")
    order_items: list["OrderItem"] = Relationship(back_populates="product")


class ProductResponse(ProductBase):
    id: UUID

class ProductCreate(ProductBase):
    pass

class ProductUpdate(SQLModel):
    name: Optional[str] = None
    price: Optional[float] = None
    stock: Optional[int] = None
    description: Optional[str] = None
    category_id: Optional[UUID] = None
    is_published: Optional[bool] = None



#CATEGORY SCHEMAS AND MODEL
class CategoryBase(SQLModel):
    name: str = Field(unique=True,nullable=False)

class Category(UUIDMixin,TimestampMixin,CategoryBase,table=True):
    __tablename__ = 'categories'
    products : List[Product] = Relationship(back_populates="category")

class CategoryResponse(CategoryBase):
    id : UUID

class CategoryCreate(CategoryBase):
    pass

class CategoryUpdate(CategoryBase):
    name: Optional[str] = None


#CART SCHEMAS AND MODEL
class CartBase(SQLModel):
    pass

class Cart(CartBase,UUIDMixin,TimestampMixin,table=True):
    __tablename__ = 'carts'
    user_id : UUID = Field(foreign_key='users.id',ondelete="CASCADE")
    items : List["CartItem"] = Relationship(back_populates="cart")
    user : Optional[User] = Relationship(back_populates="cart")
    total : float = Field(default=0,ge=0)


class CartCreate(CartBase):
    pass

class CartUpdate(CartBase):
    pass

class CartResponse(CartBase):
    id: UUID
    total: float
    items : List["CartItemResponse"] = []


#CART ITEM MODEL AND SCHEMAS
class CartItemBase(SQLModel):
    product_id : UUID= Field(foreign_key='products.id')
    quantity : int= Field(default=1,ge=1)


class CartItem(CartItemBase,UUIDMixin,TimestampMixin,table=True):
    __tablename__ = 'cart_items'
    product : Product = Relationship(back_populates="cart_items")
    cart_id : UUID = Field(foreign_key='carts.id')
    sub_total : float = Field(default=0,ge=0)
    cart : Optional[Cart] = Relationship(back_populates="items")

class CartItemUpdate(SQLModel):
    quantity: Optional[int] = Field(default=None,ge=1)

class CartItemResponse(CartItemBase):
    id : UUID
    sub_total : float



#ORDER MODEL AND SCHEMAS
class OrderStatus(str, Enum):
    pending = "pending"
    shipped = "shipped"
    delivered = "delivered"
    cancelled = "cancelled"





class OrderBase(SQLModel):
    shipping_address : str = Field(min_length=1,nullable=False)

class Order(UUIDMixin,TimestampMixin,OrderBase,table=True):
    __tablename__ = 'orders'
    user_id : UUID = Field(nullable=False,foreign_key='users.id')
    total_amount : float = Field(default=0,ge=0)
    order_items : List["OrderItem"] = Relationship(back_populates="order")
    user: Optional["User"] = Relationship(back_populates="orders")
    status: OrderStatus = Field(
        default=OrderStatus.pending,
        sa_column=Column(
            SQLEnum(OrderStatus, name="order_status")
        )
    )

class OrderResponse(OrderBase):
    id : UUID
    total_amount : float
    order_items : List["OrderItemResponse"] = []
    status : OrderStatus


class OrderUpdateForAdmin(SQLModel):
    status : OrderStatus




#ORDER ITEM MODEL AND SCHEMAS
class OrderItem(UUIDMixin,TimestampMixin,SQLModel,table=True):
    __tablename__ = 'order_items'
    order_id : UUID = Field(foreign_key='orders.id')
    product_id : UUID = Field(foreign_key='products.id')
    product_name: str = Field(nullable=False)
    product_price: float = Field(ge=0)
    quantity : int = Field(default=1,ge=1)
    sub_total : float = Field(default=0,ge=0)
    order: Optional["Order"] = Relationship(back_populates="order_items")
    product: Optional["Product"] = Relationship(back_populates="order_items")

class OrderItemResponse(SQLModel):
    id: UUID
    product_name: str
    product_price: float
    quantity: int
    sub_total: float
