from fastapi.params import Depends
from sqlalchemy.ext.asyncio import AsyncSession,create_async_engine,async_sessionmaker
from .config import settings
from typing import Annotated



engine = create_async_engine(settings.db_url)

AsyncSessionLocal = async_sessionmaker(bind=engine,expire_on_commit=False)


async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


DATABASE_DEPENDENCY = Annotated[AsyncSession,Depends(get_db)]
