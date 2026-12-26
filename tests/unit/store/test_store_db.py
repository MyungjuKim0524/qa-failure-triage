"""T-301: connection settings never expose the password (no database needed)."""

from __future__ import annotations

import pytest
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError

from qa_agent.store.db import (
    DATABASE_URL_ENV,
    DEFAULT_DATABASE_URL,
    DatabaseUrlError,
    database_url,
    make_engine,
    redact_url,
)

SENTINEL = "Synthetic-Fake-Pw-T301"
URL_WITH_SENTINEL = f"postgresql+psycopg://qa:{SENTINEL}@127.0.0.1:55441/qa_agent"


def test_default_is_local_dev_container():
    url = database_url({})
    assert url.render_as_string(hide_password=False) == DEFAULT_DATABASE_URL
    assert (url.host, url.port, url.database) == ("127.0.0.1", 55441, "qa_agent")
    assert url.drivername == "postgresql+psycopg"


def test_env_overrides_default():
    url = database_url({DATABASE_URL_ENV: URL_WITH_SENTINEL})
    assert url.password == SENTINEL
    assert database_url({DATABASE_URL_ENV: ""}).password == "qa_fake_password"


def test_redact_url_hides_password():
    shown = redact_url(URL_WITH_SENTINEL)
    assert SENTINEL not in shown and "***" in shown
    assert SENTINEL not in redact_url(database_url({DATABASE_URL_ENV: URL_WITH_SENTINEL}))
    assert SENTINEL not in repr(database_url({DATABASE_URL_ENV: URL_WITH_SENTINEL}))
    assert redact_url("not a url :::") == "<unparseable database URL>"


# Second synthetic fragment: lands in the host when '@' in a password is not encoded.
HOST_FRAGMENT = "SyntheticHostFrag"
# Passwords with unencoded '@' / ':' (REV-028 SF-3): make_url raises ValueError with the
# port text (password tail), or parses with part of the password in the host.
UNENCODED_PASSWORD_URLS = [
    f"postgresql+psycopg://qa:ab@cd:{SENTINEL}@127.0.0.1:55441/qa_agent",
    f"postgresql+psycopg://qa:{SENTINEL}@{HOST_FRAGMENT}@127.0.0.1:55441/qa_agent",
]
# REV-030 RS-1: an unencoded '@' followed by '/', '?k=' or '[', or a '/' in the username,
# leaves no '@' in the host; the password tail lands in the database, query or host.
RS1_URLS = [
    f"postgresql+psycopg://qa:ab@{HOST_FRAGMENT}/{SENTINEL}@127.0.0.1:55441/qa_agent",
    f"postgresql+psycopg://qa:ab@{HOST_FRAGMENT}?sslmode={SENTINEL}@127.0.0.1:55441/qa_agent",
    f"postgresql+psycopg://qa:ab@[{SENTINEL}]@127.0.0.1:55441/qa_agent",
    f"postgresql+psycopg://qa/x:{SENTINEL}@127.0.0.1:55441/qa_agent",
]
UNENCODED_PASSWORD_URLS += RS1_URLS


def _chain_text(exc: BaseException) -> str:
    """Message, repr and every chained exception (``__cause__`` / ``__context__``)."""
    parts, seen, todo = [], set(), [exc]
    while todo:
        cur = todo.pop()
        if cur is None or id(cur) in seen:
            continue
        seen.add(id(cur))
        parts += [str(cur), repr(cur), repr(cur.args)]
        todo += [cur.__cause__, cur.__context__]
    return "\n".join(parts)


@pytest.mark.parametrize(
    "raw",
    [
        f"::{SENTINEL}::",
        f"sqlite:///{SENTINEL}.db",
        f"mysql://qa:{SENTINEL}@h/db",
        *UNENCODED_PASSWORD_URLS,
    ],
)
def test_bad_url_error_has_no_url(raw):
    with pytest.raises(DatabaseUrlError) as exc:
        database_url({DATABASE_URL_ENV: raw})
    assert SENTINEL not in str(exc.value)
    assert exc.value.__cause__ is None
    assert exc.value.__context__ is None
    text = _chain_text(exc.value)
    assert SENTINEL not in text and HOST_FRAGMENT not in text


@pytest.mark.parametrize("raw", UNENCODED_PASSWORD_URLS)
def test_unencoded_password_url_rejected_and_redacted(raw):
    with pytest.raises(DatabaseUrlError, match="URL-encoded|not a valid database URL"):
        database_url({DATABASE_URL_ENV: raw})
    shown = redact_url(raw)
    assert SENTINEL not in shown and HOST_FRAGMENT not in shown
    assert "127.0.0.1" not in shown  # no part of the URL at all


def test_encoded_password_with_special_characters_is_accepted():
    encoded = f"postgresql+psycopg://qa:ab%40cd%3A{SENTINEL}@127.0.0.1:55441/qa_agent"
    url = database_url({DATABASE_URL_ENV: encoded})
    assert (url.host, url.port, url.password) == ("127.0.0.1", 55441, f"ab@cd:{SENTINEL}")
    assert SENTINEL not in redact_url(url)


@pytest.mark.parametrize(
    ("raw", "password"),
    [
        (
            f"postgresql+psycopg://qa:ab%40{HOST_FRAGMENT}%2F{SENTINEL}%3F%5B"
            "@127.0.0.1:55441/qa_agent",
            f"ab@{HOST_FRAGMENT}/{SENTINEL}?[",
        ),
        ("postgresql+psycopg://qa@127.0.0.1:55441/qa_agent", None),
        (
            f"postgresql+psycopg://qa:ab%40{SENTINEL}@127.0.0.1:55441/qa_agent?sslmode=disable",
            f"ab@{SENTINEL}",
        ),
    ],
    ids=["encoded-at-slash-query-bracket", "no-password", "encoded-with-query"],
)
def test_encoded_or_passwordless_url_is_not_over_rejected(raw, password):
    """RS-1 rule must not reject one '@' that ends a parsed userinfo."""
    url = database_url({DATABASE_URL_ENV: raw})
    assert (url.username, url.password) == ("qa", password)
    assert (url.host, url.port, url.database) == ("127.0.0.1", 55441, "qa_agent")
    shown = redact_url(raw)
    assert shown == redact_url(url)
    assert shown.startswith("postgresql+psycopg://qa") and "127.0.0.1:55441/qa_agent" in shown
    assert SENTINEL not in shown and HOST_FRAGMENT not in shown


@pytest.mark.parametrize(
    "raw",
    [UNENCODED_PASSWORD_URLS[1], RS1_URLS[0], RS1_URLS[1], RS1_URLS[3]],
    ids=["at-in-host", "at-slash", "at-query", "slash-in-username"],
)
def test_redact_url_object_with_stray_at_shows_no_credentials(raw):
    """A URL object has no raw text; an '@' left in host, database or query still gives the
    marker. (The '[...]' form leaves no '@' anywhere; only database_url's raw check stops it.)"""
    shown = redact_url(make_url(raw))
    assert shown == "<database URL with unencoded credentials>"


def test_engine_repr_and_connect_error_hide_password():
    # Port 1 on loopback: nothing listens, the connection is refused.
    engine = make_engine(
        database_url({DATABASE_URL_ENV: URL_WITH_SENTINEL.replace("55441", "1")}),
        connect_args={"connect_timeout": 3},
    )
    try:
        assert SENTINEL not in repr(engine)
        assert engine.hide_parameters is True
        with pytest.raises(OperationalError) as exc:
            engine.connect().close()
        assert SENTINEL not in str(exc.value)
    finally:
        engine.dispose()
