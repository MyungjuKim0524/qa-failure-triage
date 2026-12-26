"""T-301: connection settings never expose the password (no database needed)."""

from __future__ import annotations

import pytest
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


@pytest.mark.parametrize(
    "raw",
    [f"::{SENTINEL}::", f"sqlite:///{SENTINEL}.db", f"mysql://qa:{SENTINEL}@h/db"],
)
def test_bad_url_error_has_no_url(raw):
    with pytest.raises(DatabaseUrlError) as exc:
        database_url({DATABASE_URL_ENV: raw})
    assert SENTINEL not in str(exc.value)
    assert exc.value.__cause__ is None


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
