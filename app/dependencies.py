from typing import Annotated
from fastapi import Depends,status,HTTPException
from .config import settings
from .oauth2 import oauth2_scheme
import jwt
from .models import TokenData, User
from .routers.auth import get_user_by_email
from .database import DATABASE_DEPENDENCY



async def get_current_user(token: Annotated[str, Depends(oauth2_scheme)],db:DATABASE_DEPENDENCY):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
        email = payload.get("sub")
        if email is None:
            raise credentials_exception
        token_data = TokenData(email=email)
    except jwt.InvalidTokenError:
        raise credentials_exception
    user = await get_user_by_email(db=db,email=token_data.email)
    if user is None:
        raise credentials_exception
    return user

async def get_current_active_user(current_user: User = Depends(get_current_user)):
    if (current_user.is_active):
        return current_user
    return None

async def get_current_customer(current_user: User = Depends(get_current_active_user)):
    if current_user.role == "user":
        return current_user
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,detail="Unauthorized Access")


async def get_current_admin(current_user: User = Depends(get_current_active_user)):
    if current_user.role == "admin":
        return current_user
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,detail="Unauthorized Access")


CURRENT_USER = Annotated[User,Depends(get_current_customer)]
CURRENT_ADMIN = Annotated[User,Depends(get_current_admin)]