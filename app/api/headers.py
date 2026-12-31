"""Browser protections on every page, and a limit on what may be posted."""

from starlette.datastructures import MutableHeaders
from starlette.responses import PlainTextResponse

MAX_BODY_BYTES = 64 * 1024
# No scripts at all, and nothing loaded from anywhere else.
POLICY = (
    "default-src 'none'; style-src 'unsafe-inline'; img-src 'self' data:; "
    "form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
)
HEADERS = {
    "Content-Security-Policy": POLICY,
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
}


class Guarded:
    def __init__(self, app, https_only: bool):
        self.app = app
        self.headers = dict(HEADERS)
        if https_only:
            self.headers["Strict-Transport-Security"] = "max-age=31536000"

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def with_headers(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in self.headers.items():
                    headers[name] = value
            await send(message)

        sent = dict(scope["headers"])
        length = sent.get(b"content-length", b"0")
        # A form of unknown length is refused too: browsers always state it.
        if b"transfer-encoding" in sent or not length.isdigit() or (
                int(length) > MAX_BODY_BYTES):
            refusal = PlainTextResponse("That is too large.", status_code=413)
            return await refusal(scope, receive, with_headers)
        await self.app(scope, receive, with_headers)
