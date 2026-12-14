from __future__ import annotations

import pytest

from tools.web_read import WebReadError, read_public_page, validate_public_url


def _public_resolver(host: str):
    return [(None, None, None, None, ("93.184.216.34", 0))]


def test_local_url_rejected():
    with pytest.raises(WebReadError):
        validate_public_url("http://127.0.0.1/page", resolver=lambda h: [(None, None, None, None, ("127.0.0.1", 0))])


@pytest.mark.asyncio
async def test_public_fixture_via_handler():
    class FakeSession:
        def get(self, url, allow_redirects=True):
            outer_url = url

            class Resp:
                url = outer_url
                content_type = "text/plain"
                status = 200

                def raise_for_status(self):
                    return None

                async def __aenter__(self):
                    return self

                async def __aexit__(self, *args):
                    return False

                @property
                def content(self):
                    class C:
                        async def iter_chunked(self, n):
                            yield b"Hello web"

                    return C()

            return Resp()

        async def close(self):
            return None

    result = await read_public_page(
        "https://example.com/hello",
        session=FakeSession(),
        resolver=_public_resolver,
    )
    assert result.url.startswith("https://")
    assert "Hello" in result.text
