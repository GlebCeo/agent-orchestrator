from arq.connections import RedisSettings
from app.config import settings
from app.worker.tasks import execute_run

async def startup(ctx):
    import redis.asyncio as aioredis
    ctx["redis"] = await aioredis.from_url(settings.REDIS_URL)

async def shutdown(ctx):
    await ctx["redis"].aclose()

class WorkerSettings:
    functions = [execute_run]
    redis_settings = RedisSettings.from_dsn(settings.REDIS_URL)
    on_startup = startup
    on_shutdown = shutdown
    max_tries = 3
    job_timeout = 300
