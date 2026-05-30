from fastapi import APIRouter,HTTPException,status,Depends
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlmodel import select
from ..models import UserCreate,User,Token
from ..database import DATABASE_DEPENDENCY
from ..security import get_password_hash,verify_password
from typing import Annotated
from ..oauth2 import create_access_token
from ..logger_config import  logger
from ..rate_limiter import rate_limiter


router = APIRouter(
    prefix="/auth",
    tags=["Auth"],
)

async def get_user_by_email(email: str,db:AsyncSession):
    user_result = await db.execute(select(User).where(User.email == email).options(selectinload(User.cart)))
    user = user_result.scalar_one_or_none()
    return user

async def authenticate_user(db:AsyncSession,email:str, password:str):
    user_result = await db.execute(select(User).where(User.email == email))
    existing_user = user_result.scalar_one_or_none()
    if not existing_user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,detail="Incorrect email or password")
    if not verify_password(password, existing_user.hashed_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,detail="Incorrect email or password")
    return existing_user





@router.post("/signup",dependencies=[Depends(rate_limiter(3,60))],status_code=status.HTTP_201_CREATED)
async def signup(user_data : UserCreate,db:DATABASE_DEPENDENCY):
    existing_user = await get_user_by_email(user_data.email,db)
    if existing_user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,detail="Email already registered")
    password_hash= get_password_hash(user_data.password)
    user_info = User(**user_data.model_dump(),hashed_password=password_hash)
    db.add(user_info)
    await db.commit()
    await db.refresh(user_info)
    logger.info(f"{user_info.email} [{user_info.id}] signed up")
    return {"Message": "User created successfully!"}

@router.post("/login",
dependencies=[Depends(rate_limiter(5,60))])
async def login(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
        db:DATABASE_DEPENDENCY
) -> Token:
    user = await authenticate_user(db=db,email=form_data.username, password=form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token =await create_access_token(
        payload={"sub": user.email},expires_delta=None
    )
    logger.info(f"{user.email} [{user.id}] requested access token")
    return Token(access_token=access_token, token_type="bearer")




