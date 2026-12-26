"""Database connection settings (Phase 3, T-301).

The connection string comes only from the ``QA_DATABASE_URL`` environment variable.
When it is unset the local development value is used: the ``docker-compose.yml``
container on ``127.0.0.1:55441`` with a local-only, fake password (DEC-040). No real
secret belongs in code, files or logs.

Never print or log a URL as given: use :func:`redact_url`, which hides the password.
SQLAlchemy's own ``repr(URL)`` and ``Engine`` repr also hide it.
"""

from __future__ import annotations

import os
from collections.abc import Mapping

from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError

DATABASE_URL_ENV = "QA_DATABASE_URL"

# Local development value only (docker-compose.yml, .env.example). Fake password.
DEFAULT_DATABASE_URL = "postgresql+psycopg://qa:qa_fake_password@127.0.0.1:55441/qa_agent"


class DatabaseUrlError(ValueError):
    """The configured URL is unusable. The message never contains the URL itself."""


def _parse(raw: str) -> URL | None:
    """``make_url(raw)``, or ``None`` when it cannot be parsed.

    ``make_url`` raises ``ArgumentError`` and also ``ValueError`` (a non-integer port,
    e.g. from an unencoded ``@`` or ``:`` in the password); the ``ValueError`` message holds
    the port text, i.e. part of the password (REV-028 SF-3). The parser's exception is
    dropped here so callers raise with no ``__cause__`` and no ``__context__``.
    """
    try:
        return make_url(raw)
    except (ArgumentError, ValueError):
        return None


def _host_has_credentials(url: URL) -> bool:
    """An unencoded ``@`` in the password leaves part of the password in the host."""
    return "@" in (url.host or "")


def database_url(environ: Mapping[str, str] | None = None) -> URL:
    """The URL from ``QA_DATABASE_URL``, or the local development default."""
    env = os.environ if environ is None else environ
    raw = env.get(DATABASE_URL_ENV) or DEFAULT_DATABASE_URL
    url = _parse(raw)
    # Raised outside any ``except`` block: the URL (and any password in it) is in neither
    # the message nor a chained exception.
    if url is None:
        raise DatabaseUrlError(f"{DATABASE_URL_ENV} is not a valid database URL")
    if _host_has_credentials(url):
        raise DatabaseUrlError(
            f"{DATABASE_URL_ENV} is not a valid database URL: "
            "credentials must be URL-encoded (e.g. '@' as %40)"
        )
    if url.get_backend_name() != "postgresql":
        raise DatabaseUrlError(f"{DATABASE_URL_ENV} must be a PostgreSQL URL (DEC-008)")
    return url


def redact_url(url: URL | str) -> str:
    """The URL as text with the password replaced by ``***``."""
    parsed = _parse(url) if isinstance(url, str) else url
    if parsed is None:
        return "<unparseable database URL>"
    if _host_has_credentials(parsed):
        return "<database URL with unencoded credentials>"
    return parsed.render_as_string(hide_password=True)


def make_engine(url: URL | None = None, **kwargs: object) -> Engine:
    """Engine for ``url`` (default: :func:`database_url`). ``hide_parameters`` keeps
    bound values (which may hold run data) out of error messages."""
    kwargs.setdefault("hide_parameters", True)
    return create_engine(url if url is not None else database_url(), **kwargs)
