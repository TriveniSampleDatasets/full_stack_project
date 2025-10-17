import os
import redis.asyncio as redis

redis_host = os.environ.get('REDIS_HOST', 'localhost')
redis_client = redis.Redis(host=redis_host, port=6379, db=0)

async def add_key_value_redis(key, value, expire=None):
    await redis_client.set(key, value)
    if expire:
        await redis_client.expire(key, expire)

async def get_value_redis(key):
    value = await redis_client.get(key)
    if value is not None:
        return value.decode('utf-8')
    return None

async def delete_key_redis(key):
    await redis_client.delete(key)
