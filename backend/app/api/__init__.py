"""API routers.

`include_routers(app)` imports every module in this package and adds its
`router`, if it has one, under `/api`. A new endpoint file therefore needs no
change to `main.py`. A router's own paths leave out `/api`.
"""

import importlib
import pkgutil

from fastapi import APIRouter, FastAPI


def include_routers(app: FastAPI) -> None:
    for module_info in sorted(pkgutil.iter_modules(__path__), key=lambda m: m.name):
        module = importlib.import_module(f"{__name__}.{module_info.name}")
        router = getattr(module, "router", None)
        if isinstance(router, APIRouter):
            app.include_router(router, prefix="/api")
