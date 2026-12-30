"""Engine factory. Driver: pure-Python pg8000 (psycopg's native DLL is blocked by host policy).

Neon + pg8000: pg8000 does not understand `sslmode` / `channel_binding` URL params, so they are
stripped and TLS is enabled through an explicit SSL context.
"""
from __future__ import annotations

import os
import ssl
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.pool import NullPool

_STRIP = {"sslmode", "channel_binding"}


def normalize_url(url: str) -> str:
    url = url.strip().strip('"').strip("'")
    for prefix in ("postgresql+psycopg://", "postgresql://", "postgres://"):
        if url.startswith(prefix):
            url = "postgresql+pg8000://" + url[len(prefix):]
            break
    parts = urlsplit(url)
    q = [(k, v) for k, v in parse_qsl(parts.query) if k not in _STRIP]
    return urlunsplit(parts._replace(query=urlencode(q)))


def make_engine(url: str, *, null_pool: bool = False, connect_timeout: float | None = None) -> Engine:
    kw = {"poolclass": NullPool} if null_pool else {}
    connect_args: dict = {"ssl_context": ssl.create_default_context()}
    if connect_timeout is not None:
        connect_args["timeout"] = connect_timeout
    return create_engine(
        normalize_url(url),
        pool_pre_ping=True,
        connect_args=connect_args,
        **kw,
    )


def database_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set (see .env.example)")
    return url
