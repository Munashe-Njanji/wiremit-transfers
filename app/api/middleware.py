"""Request-scoped middleware: assigns a unique request ID to every inbound
request and echoes it back in the response headers and error payloads.

The request ID is sourced from the ``X-Request-ID`` header when the caller
supplies one, otherwise a UUID4 is generated.  It is stored on the ASGI
scope under the key ``"request_id"`` so handlers and error formatters can
read it without coupling to a thread-local.
"""
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

REQUEST_ID_HEADER = "X-Request-ID"


class RequestIDMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = request.headers.get(REQUEST_ID_HEADER) or str(uuid.uuid4())
        # Attach to scope so it is readable from anywhere with access to the Request.
        request.state.request_id = request_id
        response: Response = await call_next(request)
        response.headers[REQUEST_ID_HEADER] = request_id
        return response


def get_request_id(request: Request) -> str:
    """Safe accessor — returns empty string if middleware was not installed
    (e.g. in some test setups that bypass the middleware stack)."""
    return getattr(request.state, "request_id", "")
