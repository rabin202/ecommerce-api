from fastapi import HTTPException, status, Request
from .redis import redis_client


def rate_limiter(limit: int, window: int):

    async def limiter(request: Request):

        ip = request.client.host

        key = f"rate_limit:{request.url.path}:{ip}"

        count = await redis_client.incr(key)

        if count == 1:
            await redis_client.expire(key, window)

        if count > limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests"
            )

    return limiter