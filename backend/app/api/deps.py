from datetime import datetime

from fastapi import Depends, FastAPI, Request
from fastapi.dependencies.models import Dependant
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from sqlalchemy.orm import Session as DbSession

from app.clock import get_now
from app.db import get_db
from app.errors import ApiError, error_response, validation_message
from app.models import User
from app.services import accounts

COOKIE_NAME = "session"


def get_current_user(
    request: Request,
    db: DbSession = Depends(get_db),
    now: datetime = Depends(get_now),
) -> User:
    """The signed-in user, or 401 `not_authenticated`."""
    user = accounts.user_for_token(db, request.cookies.get(COOKIE_NAME), now)
    if user is None:
        raise ApiError(401, "not_authenticated", "Please sign in.")
    return user


def _needs_login(dependant: Dependant) -> bool:
    return any(
        sub.call is get_current_user or _needs_login(sub) for sub in dependant.dependencies
    )


def _login_probe() -> None:
    """Does nothing. Its route runs `get_current_user` and nothing else."""


_probes: dict[int, object] = {}


def _login_check_for(route: APIRoute, app: FastAPI):
    """A handler that runs only the login check, or None if the route needs no login."""
    key = id(route)
    if key not in _probes:
        if _needs_login(route.dependant):
            probe_route = APIRoute(
                route.path,
                endpoint=_login_probe,
                dependencies=[Depends(get_current_user)],
                dependency_overrides_provider=app,
            )
            _probes[key] = probe_route.get_route_handler()
        else:
            _probes[key] = None
    return _probes[key]


async def _login_first_validation_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """The 422 handler, with login (401) checked first.

    FastAPI parses the body before it runs dependencies, so a signed-out request whose
    body is not valid JSON fails validation before `get_current_user` runs. Here, on any
    validation failure on a route that needs a signed-in user, the login check runs first
    and its 401 wins. Because it works from the route FastAPI matched, endpoints added by
    any issue get the same order without extra work.
    """
    route = request.scope.get("route")
    if isinstance(route, APIRoute):
        check = _login_check_for(route, request.app)
        if check is not None:
            try:
                await check(request)
            except ApiError as login_error:
                return error_response(login_error.status, login_error.code, login_error.message)
    return error_response(422, "validation_error", validation_message(exc))


def login_before_shape(app: FastAPI) -> None:
    """Make login (401) win over the request's shape (422) on every endpoint.

    Call after `register_handlers(app)`, which installs the plain 422 handler.
    """
    app.add_exception_handler(RequestValidationError, _login_first_validation_handler)
