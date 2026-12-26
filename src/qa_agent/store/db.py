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


def _credentials_outside_userinfo(raw: str, url: URL) -> bool:
    """A second ``@``, or an ``@`` with no parsed username: part of the credentials landed
    in the host, database or query, or was dropped (REV-030 RS-1).

    SQLAlchemy's password is ``[^@]*`` and ends at the first ``@``; the host then ends at
    the next ``/``, ``?`` or ``[``, so an unencoded ``@`` followed by one of them leaves no
    ``@`` in the host. A ``/`` in the username stops userinfo from parsing at all and the
    whole password goes to the database name.
    """
    return raw.count("@") > 1 or ("@" in raw and url.username is None)


def _at_in_database_or_query(url: URL) -> bool:
    """An ``@`` left in the database name or a query value (a ``URL`` object has no raw
    text to count ``@`` in)."""
    values = [url.database or ""]
    for value in url.query.values():
        values += [value] if isinstance(value, str) else list(value)
    return any("@" in v for v in values)


def database_url(environ: Mapping[str, str] | None = None) -> URL:
    """The URL from ``QA_DATABASE_URL``, or the local development default."""
    env = os.environ if environ is None else environ
    raw = env.get(DATABASE_URL_ENV) or DEFAULT_DATABASE_URL
    url = _parse(raw)
    # Raised outside any ``except`` block: the URL (and any password in it) is in neither
    # the message nor a chained exception.
    if url is None:
        raise DatabaseUrlError(f"{DATABASE_URL_ENV} is not a valid database URL")
    if _credentials_outside_userinfo(raw, url) or _host_has_credentials(url):
        raise DatabaseUrlError(
            f"{DATABASE_URL_ENV} is not a valid database URL: credentials must be "
            "URL-encoded (e.g. '@' as %40, '/' as %2F, '?' as %3F, '[' as %5B)"
        )
    if url.get_backend_name() != "postgresql":
        raise DatabaseUrlError(f"{DATABASE_URL_ENV} must be a PostgreSQL URL (DEC-008)")
    return url


def redact_url(url: URL | str) -> str:
    """The URL as text with the password replaced by ``***``.

    When the credentials are not confined to the userinfo, a fixed marker is returned
    instead: part of the password would sit where ``hide_password`` does not hide it. A
    ``URL`` object has no raw text, so there only an ``@`` left in the host, database or
    query is detectable; :func:`database_url` checks the raw text before any URL exists.
    """
    if isinstance(url, str):
        parsed = _parse(url)
        if parsed is None:
            return "<unparseable database URL>"
        if _credentials_outside_userinfo(url, parsed):
            return "<database URL with unencoded credentials>"
    else:
        parsed = url
        if _at_in_database_or_query(parsed):
            return "<database URL with unencoded credentials>"
    if _host_has_credentials(parsed):
        return "<database URL with unencoded credentials>"
    return parsed.render_as_string(hide_password=True)


def make_engine(url: URL | None = None, **kwargs: object) -> Engine:
    """Engine for ``url`` (default: :func:`database_url`). ``hide_parameters`` keeps
    bound values (which may hold run data) out of error messages."""
    kwargs.setdefault("hide_parameters", True)
    return create_engine(url if url is not None else database_url(), **kwargs)
