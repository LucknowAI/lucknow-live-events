"""Unit tests for asyncpg `sslmode` and `channel_binding` URL parsing in `api.core.database`."""

import ssl

import pytest

from api.core.database import _prepare_engine_url


@pytest.mark.parametrize(
    ("raw_url", "expected_query", "expects_ssl"),
    [
        (
            "postgresql+asyncpg://u:p@host/db?sslmode=require",
            {},
            True,
        ),
        (
            "postgresql+asyncpg://u:p@host/db?sslmode=require&channel_binding=require",
            {},
            True,
        ),
        (
            "postgresql+asyncpg://u:p@host/db?sslmode=require&channel_binding=require&application_name=api",
            {"application_name": "api"},
            True,
        ),
        (
            "postgresql+asyncpg://u:p@host/db?application_name=api&sslmode=verify-full",
            {"application_name": "api"},
            True,
        ),
        (
            "postgresql+asyncpg://u:p@host/db?sslmode=verify-ca",
            {},
            True,
        ),
        (
            "postgresql+asyncpg://u:p@host/db?sslmode=disable",
            {},
            False,
        ),
        (
            "postgresql+asyncpg://u:p@host/db?sslmode=disable&channel_binding=prefer",
            {},
            False,
        ),
        (
            "postgresql+asyncpg://u:p@host/db?channel_binding=require",
            {},
            False,
        ),
        (
            "postgresql+asyncpg://u:sslmode_in_password@host/sslmode_db",
            {},
            False,
        ),
    ],
    ids=[
        "require-only",
        "require-and-channel-binding-both-removed",
        "preserves-unrelated-param-after-removed-params",
        "verify-full-after-other-param",
        "verify-ca",
        "disable-only",
        "disable-and-channel-binding-both-removed",
        "channel-binding-only-removed",
        "substring-not-query-param",
    ],
)
def test_prepare_engine_url_handles_sslmode(raw_url, expected_query, expects_ssl):
    url, connect_args = _prepare_engine_url(raw_url)
    assert dict(url.query) == expected_query
    assert url.database in ("db", "sslmode_db")
    if expects_ssl:
        assert isinstance(connect_args.get("ssl"), ssl.SSLContext)
    else:
        assert "ssl" not in connect_args


def test_prepare_engine_url_keeps_valid_query_separator():
    url, connect_args = _prepare_engine_url(
        "postgresql+asyncpg://u:p@host/db?sslmode=require&channel_binding=require"
    )
    rendered = url.render_as_string(hide_password=True)
    assert rendered == "postgresql+asyncpg://u:***@host/db"
    assert isinstance(connect_args.get("ssl"), ssl.SSLContext)


@pytest.mark.parametrize("bad_mode", ["requir", "prefer", "allow"])
def test_prepare_engine_url_rejects_unknown_sslmode(bad_mode):
    with pytest.raises(ValueError, match="Unsupported sslmode"):
        _prepare_engine_url(f"postgresql+asyncpg://u:p@host/db?sslmode={bad_mode}")
