"""Per-browser data separation.

The frontend sends a random ID in the X-Client-Id header. Datasets are owned by that ID, and
database lookups only return the current visitor's rows. This is not a login: anyone who has
the ID can read that visitor's data.
"""
import re
from contextvars import ContextVar
from typing import Optional

from fastapi import Header

_CLIENT_ID_RE = re.compile(r"[A-Za-z0-9-]{32,64}")

_client_id: ContextVar[Optional[str]] = ContextVar("client_id", default=None)


async def bind_client_id(x_client_id: Optional[str] = Header(default=None)) -> None:
    # Must stay async: a sync dependency runs in a worker thread and the value would be lost.
    valid = x_client_id is not None and _CLIENT_ID_RE.fullmatch(x_client_id)
    _client_id.set(x_client_id if valid else None)


def current_client_id() -> Optional[str]:
    return _client_id.get()
