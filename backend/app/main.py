import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import include_routers
from app.api.deps import login_before_shape
from app.errors import register_handlers
from app.services import retention


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Clean up old data at startup and then every hour. Errors are logged inside
    # and never stop the app.
    task = asyncio.create_task(retention.purge_forever())
    try:
        yield
    finally:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


app = FastAPI(title="Caffeine tracker", lifespan=lifespan)

register_handlers(app)
include_routers(app)
login_before_shape(app)
