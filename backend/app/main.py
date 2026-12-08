from fastapi import FastAPI

from app.api import include_routers

app = FastAPI(title="Caffeine tracker")

include_routers(app)
