from datetime import UTC, datetime


def get_now() -> datetime:
    """The current UTC time, in whole seconds.

    Endpoints use `Depends(get_now)` and pass the value on to services, so
    tests can fix the time. Nothing else reads the clock, except the clean-up
    task.
    """
    return datetime.now(UTC).replace(microsecond=0)
