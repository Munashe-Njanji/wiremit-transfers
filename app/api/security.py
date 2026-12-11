"""HTTP security headers middleware.

Adds conservative security headers to every response.  These headers do not
make the application secure on their own — authentication and authorisation
are out of scope for this iteration — but they establish a sensible baseline
and are low-cost to add.

Headers applied:
  X-Content-Type-Options: nosniff        — prevents MIME-sniffing
  X-Frame-Options: DENY                  — prevents clickjacking in older browsers
  X-XSS-Protection: 0                    — modern browsers ignore this; set to 0
                                           to avoid activating buggy XSS filters
  Referrer-Policy: strict-origin-when-cross-origin
  Content-Security-Policy: (restrictive default; adjust if the UI needs inline scripts)
  Strict-Transport-Security: (HSTS — only applied in production to avoid breaking
                               local HTTP development)
  Permissions-Policy: minimal surface area
"""
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "X-XSS-Protection": "0",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Content-Security-Policy": (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline'; "   # Swagger UI requires inline scripts
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; "
        "font-src 'self'; "
        "connect-src 'self'; "
        "frame-ancestors 'none'"
    ),
    "Permissions-Policy": "geolocation=(), camera=(), microphone=()",
}

_HSTS = "max-age=31536000; includeSubDomains"


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, *, is_production: bool = False) -> None:
        super().__init__(app)
        self._is_production = is_production

    async def dispatch(self, request: Request, call_next) -> Response:
        response: Response = await call_next(request)
        for name, value in _HEADERS.items():
            response.headers[name] = value
        if self._is_production:
            response.headers["Strict-Transport-Security"] = _HSTS
        return response
