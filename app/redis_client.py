import redis

from .config import get_settings

settings = get_settings()

# Shared Redis client. Wired and ready for caching, rate limiting, idempotency
# keys, or pub/sub. Lightly used today (readiness probe) on purpose.
redis_client = redis.from_url(settings.redis_url, decode_responses=True)
