"""Serve only generated public JSON with CDN-friendly response headers."""
from pathlib import Path
import re

from datasette import hookimpl

ASSETS = Path(__file__).resolve().parent.parent / "chart-data"
ROUTE = re.compile(r"/chart-data/([0-9a-f]{64}\.json)")
PRIVATE = {b"authorization", b"cookie", b"range"}

@hookimpl
def asgi_wrapper():
    def wrapper(app):
        async def serve(scope, receive, send):
            match = ROUTE.fullmatch(scope.get("path", ""))
            method = scope.get("method")
            if scope["type"] != "http" or method not in {"GET", "HEAD"} or not match:
                return await app(scope, receive, send)
            try:
                body = (ASSETS / match[1]).read_bytes()
            except FileNotFoundError:
                return await app(scope, receive, send)

            private = bool(scope.get("query_string")) or any(
                key.lower() in PRIVATE for key, _ in scope.get("headers", ())
            )
            await send({
                "type": "http.response.start",
                "status": 200,
                "headers": [
                    (b"content-type", b"application/json; charset=utf-8"),
                    (b"content-length", str(len(body)).encode("ascii")),
                    (b"cache-control", b"private, no-store" if private
                     else b"public, max-age=31536000, immutable"),
                    (b"x-content-type-options", b"nosniff"),
                ],
            })
            await send({"type": "http.response.body", "body": b"" if method == "HEAD" else body})
        return serve
    return wrapper
