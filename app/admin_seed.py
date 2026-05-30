import asyncio

from .models  import User,Role
from .database import AsyncSessionLocal
from .config import settings
from sqlmodel import select
from sqlalchemy.ext.asyncio import AsyncSession
from .security import get_password_hash




async def create_admin(db:AsyncSession):

    admin_exists = await db.execute(select(User).where(User.username == settings.admin_username))
    admin_exists = admin_exists.scalar_one_or_none()

    if not admin_exists:
        admin = User(
            username=settings.admin_username,
            full_name=settings.admin_full_name,
            email=settings.admin_email,
            role=Role.admin,
            hashed_password=get_password_hash(settings.admin_password),
            is_active=True,
        )
        db.add(admin)
        await db.commit()
        print("Admin user created successfully!")
    else:
        print("Admin user already exists.")

async def main():
    async with AsyncSessionLocal() as db:
        await create_admin(db)


if __name__ == "__main__":
    asyncio.run(main())


