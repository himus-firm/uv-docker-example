import asyncio

import httpx
import pytest

from uv_docker_example import app, hello


@pytest.fixture
def loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


def _asgi_get(path):
    """Build a minimal ASGI HTTP request for `path` and collect the response."""
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "root_path": "",
        "query_string": b"",
        "headers": [(b"host", b"testserver")],
        "client": ("testclient", 50000),
        "server": ("testserver", 80),
    }

    async def call():
        messages = []

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message):
            messages.append(message)

        await app(scope, receive, send)
        return messages

    return call


def test_root_asgi(benchmark, loop):
    """Request handling of `GET /` by the ASGI app, without any HTTP client."""
    call = _asgi_get("/")

    messages = benchmark(lambda: loop.run_until_complete(call()))

    assert messages[0]["status"] == 200
    assert messages[1]["body"] == b'"Hello world"'


def test_root_http_client(benchmark, loop):
    """`GET /` end to end through an HTTP client, on the same event loop."""
    client = httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    )

    response = benchmark(lambda: loop.run_until_complete(client.get("/")))
    loop.run_until_complete(client.aclose())

    assert response.status_code == 200
    assert response.json() == "Hello world"


def test_openapi_schema(benchmark):
    """OpenAPI schema generation, done on the first `GET /openapi.json`."""

    def generate():
        app.openapi_schema = None
        return app.openapi()

    schema = benchmark(generate)

    assert "/" in schema["paths"]


def test_hello_cli(benchmark, capsys):
    """The `hello` command-line entrypoint."""
    benchmark(hello)

    assert "Hello world" in capsys.readouterr().out
