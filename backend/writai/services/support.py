from __future__ import annotations

import hashlib
import hmac
import logging
import re
import threading
import time
import uuid
from collections.abc import Callable, Mapping
from contextvars import ContextVar
from typing import Any, TypeVar, cast

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.datastructures import Headers, MutableHeaders
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from writai.config import settings

CORRELATION_ID_HEADER = "X-Correlation-ID"
INTERNAL_SERVICE_AUTH_HEADER = "X-writ.ai-Internal-Authorization"
DEMO_FRONTEND_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]
_CORRELATION_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$")
_correlation_id: ContextVar[str | None] = ContextVar("writai_correlation_id", default=None)
logger = logging.getLogger(__name__)
_logging_configured = False

PUBLIC_INTAKE_ROUTES: frozenset[str] = frozenset(
    {
        "/webhooks/hexclave",
        "/intake/slack/{workspace_id}",
        "/intake/slack/{workspace_id}/reaction",
        "/intake/crustdata/person/capture",
    }
)

ResponseModel = TypeVar("ResponseModel", bound=BaseModel)


class _CorrelationIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        for field in ("correlation_id", "method", "path", "status", "duration_ms"):
            if not hasattr(record, field):
                setattr(record, field, "-")
        return True


def configure_logging() -> None:
    """Configure one process-wide structured request-log formatter."""

    global _logging_configured
    if _logging_configured:
        return
    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    log_format = (
        "timestamp=%(asctime)s level=%(levelname)s logger=%(name)s "
        "message=%(message)s correlation_id=%(correlation_id)s method=%(method)s "
        "path=%(path)s status=%(status)s duration_ms=%(duration_ms)s"
    )
    logging.basicConfig(
        level=level,
        format=log_format,
        force=False,
    )
    for handler in logging.getLogger().handlers:
        handler.addFilter(_CorrelationIdFilter())
        handler.setFormatter(logging.Formatter(log_format))
    # httpx logs raw request URLs at INFO, including workspace IDs and unmatched paths.
    # httpx2 (pulled in by anthropic 2, and preferred by Starlette's TestClient when
    # installed) logs the same lines under its own logger name.
    for client_logger in ("httpx", "httpx2"):
        logging.getLogger(client_logger).setLevel(logging.WARNING)
    # The sanitised request line deliberately replaces uvicorn's access line: its raw
    # path carries workspace IDs, while this service logs the registered route template.
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    _logging_configured = True


class TokenBucketLimiter:
    """Per-worker token buckets for bounded public-intake verification work.

    N uvicorn workers have N independent buckets, so the effective limit is N times
    the configured value. A shared limiter needs Redis and is out of scope; adding a
    dependency without shared state would retain the same limitation at extra cost.
    """

    def __init__(
        self,
        requests_per_minute: int,
        *,
        clock: Callable[[], float] = time.perf_counter,
    ) -> None:
        if requests_per_minute < 1:
            raise ValueError("requests_per_minute must be at least 1")
        self._capacity = float(requests_per_minute)
        self._refill_per_second = self._capacity / 60.0
        self._refill_window_seconds = 60.0
        self._clock = clock
        self._buckets: dict[tuple[str, str], tuple[float, float]] = {}
        self._lock = threading.RLock()

    def allow(self, route_template: str, client_host: str) -> bool:
        now = self._clock()
        key = (route_template, client_host)
        with self._lock:
            self._evict_idle(now)
            tokens, last_refill = self._buckets.get(key, (self._capacity, now))
            tokens = min(
                self._capacity,
                tokens + (now - last_refill) * self._refill_per_second,
            )
            allowed = tokens >= 1.0
            if allowed:
                tokens -= 1.0
            self._buckets[key] = (tokens, now)
            return allowed

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()

    def _evict_idle(self, now: float) -> None:
        expired = [
            key
            for key, (_tokens, last_refill) in self._buckets.items()
            if now - last_refill > self._refill_window_seconds
        ]
        for key in expired:
            del self._buckets[key]


public_intake_limiter = TokenBucketLimiter(
    settings.public_intake_rate_limit_per_minute
)


def _public_intake_route(path: str) -> str | None:
    if path in PUBLIC_INTAKE_ROUTES:
        return path
    prefix = "/intake/slack/"
    suffix = path[len(prefix) :] if path.startswith(prefix) else ""
    if suffix and "/" not in suffix:
        return "/intake/slack/{workspace_id}"
    if suffix.endswith("/reaction") and "/" not in suffix[: -len("/reaction")]:
        return "/intake/slack/{workspace_id}/reaction"
    return None


class PublicIntakeRateLimitMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not settings.rate_limit_enabled:
            await self.app(scope, receive, send)
            return
        route_template = _public_intake_route(scope["path"])
        client = scope.get("client")
        client_host = client[0] if client else "<unknown>"
        if route_template is not None and not public_intake_limiter.allow(
            route_template, client_host
        ):
            raise ApiError(
                status_code=429,
                code="RATE_LIMITED",
                message="The public intake rate limit was exceeded.",
                retryable=True,
            )
        await self.app(scope, receive, send)


def internal_service_token(secret: str) -> str:
    """Derive a non-secret-bearing capability for authority write routes."""

    return hmac.new(
        secret.encode("utf-8"),
        b"writai:internal-authority-write:v1",
        hashlib.sha256,
    ).hexdigest()


def require_internal_service(request: Request, *, secret: str) -> None:
    supplied = request.headers.get(INTERNAL_SERVICE_AUTH_HEADER, "")
    expected = internal_service_token(secret)
    if not supplied or not hmac.compare_digest(supplied, expected):
        raise ApiError(
            status_code=403,
            code="INTERNAL_SERVICE_AUTH_REQUIRED",
            message="This authority write route is restricted to a trusted service.",
        )


class ApiError(Exception):
    """A safe, deterministic error that may cross a writ.ai API boundary."""

    def __init__(
        self,
        *,
        status_code: int,
        code: str,
        message: str,
        retryable: bool = False,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.retryable = retryable
        self.details = details


def new_correlation_id() -> str:
    return str(uuid.uuid4())


def _validated_correlation_id(candidate: str | None) -> str:
    if candidate and _CORRELATION_ID_PATTERN.fullmatch(candidate):
        return candidate
    return new_correlation_id()


def current_correlation_id() -> str:
    """Return the active request correlation ID, creating one for local events if needed."""

    correlation_id = _correlation_id.get()
    if correlation_id is None:
        correlation_id = new_correlation_id()
        _correlation_id.set(correlation_id)
    return correlation_id


def correlated_payload(
    payload: BaseModel | Mapping[str, Any], *, correlation_id: str | None = None
) -> dict[str, Any]:
    """Create a JSON-ready API payload with a top-level correlation ID."""

    if isinstance(payload, BaseModel):
        body = payload.model_dump(mode="json")
    else:
        body = dict(payload)
    body["correlation_id"] = correlation_id or current_correlation_id()
    return body


def event_payload(
    event_type: str,
    data: BaseModel | Mapping[str, Any],
    *,
    correlation_id: str | None = None,
) -> dict[str, Any]:
    """Build the shared envelope used by service event streams."""

    if isinstance(data, BaseModel):
        event_data = data.model_dump(mode="json")
    else:
        event_data = dict(data)
    return {
        "event": event_type,
        "data": event_data,
        "correlation_id": correlation_id or current_correlation_id(),
    }


def error_payload(error: ApiError, *, correlation_id: str | None = None) -> dict[str, Any]:
    body: dict[str, Any] = {
        "error": {
            "code": error.code,
            "message": error.message,
            "retryable": error.retryable,
        },
        "correlation_id": correlation_id or current_correlation_id(),
    }
    if error.details is not None:
        body["error"]["details"] = error.details
    return body


def _error_response(error: ApiError) -> JSONResponse:
    return JSONResponse(status_code=error.status_code, content=error_payload(error))


async def _api_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    return _error_response(cast(ApiError, exc))


async def _validation_error_handler(
    _request: Request, exc: Exception
) -> JSONResponse:
    validation_error = cast(RequestValidationError, exc)
    issues = [
        {
            "location": ".".join(str(item) for item in issue["loc"]),
            "type": issue["type"],
        }
        for issue in validation_error.errors()
    ]
    return _error_response(
        ApiError(
            status_code=422,
            code="INVALID_REQUEST",
            message="The request payload is invalid.",
            details={"issues": issues},
        )
    )


async def _http_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    http_error = cast(StarletteHTTPException, exc)
    codes = {
        404: "NOT_FOUND",
        405: "METHOD_NOT_ALLOWED",
        409: "INVALID_STATE",
    }
    message = (
        http_error.detail
        if isinstance(http_error.detail, str)
        else "The request could not be completed."
    )
    return _error_response(
        ApiError(
            status_code=http_error.status_code,
            code=codes.get(http_error.status_code, "HTTP_ERROR"),
            message=message,
            retryable=http_error.status_code >= 500,
        )
    )


class CorrelationIdMiddleware:
    """Bind one safe correlation ID to a request, its response, and downstream calls."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_headers = Headers(scope=scope)
        correlation_id = _validated_correlation_id(
            request_headers.get(CORRELATION_ID_HEADER)
        )
        context_token = _correlation_id.set(correlation_id)
        response_started = False
        status = 500
        started_at = time.perf_counter()

        async def send_with_correlation_id(message: Message) -> None:
            nonlocal response_started, status
            if message["type"] == "http.response.start":
                response_started = True
                status = message["status"]
                response_headers = MutableHeaders(scope=message)
                response_headers[CORRELATION_ID_HEADER] = correlation_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_correlation_id)
        except ApiError as exc:
            if response_started:
                raise
            await _error_response(exc)(scope, receive, send_with_correlation_id)
        except Exception:
            if response_started:
                raise
            logger.exception(
                "Unhandled writ.ai API error",
                extra={"correlation_id": correlation_id},
            )
            await _error_response(
                ApiError(
                    status_code=500,
                    code="INTERNAL_ERROR",
                    message="The service could not complete the request.",
                    retryable=True,
                )
            )(scope, receive, send_with_correlation_id)
        finally:
            route = scope.get("route")
            # Never log the raw path: it may contain workspace IDs or other user data.
            route_path = getattr(route, "path", "<unmatched>")
            logger.info(
                "request",
                extra={
                    "correlation_id": correlation_id,
                    "method": scope["method"],
                    "path": route_path,
                    "status": status,
                    "duration_ms": (time.perf_counter() - started_at) * 1000,
                },
            )
            _correlation_id.reset(context_token)


def install_api_support(app: FastAPI) -> None:
    """Install the same correlation and error contract on every service."""

    configure_logging()
    app.add_exception_handler(ApiError, _api_error_handler)
    app.add_exception_handler(RequestValidationError, _validation_error_handler)
    app.add_exception_handler(StarletteHTTPException, _http_error_handler)
    app.add_middleware(PublicIntakeRateLimitMiddleware)
    app.add_middleware(CorrelationIdMiddleware)


def post_model(
    *,
    url: str,
    payload: BaseModel,
    response_model: type[ResponseModel],
    upstream_name: str,
    upstream_code: str,
    timeout_seconds: float,
    internal_secret: str | None = None,
) -> ResponseModel:
    """POST to another service and map transport/protocol failures deterministically.

    ``internal_secret`` attaches the internal-service capability for routes guarded by
    ``require_internal_service``; ``None`` sends exactly the headers it always has.
    """

    correlation_id = current_correlation_id()
    headers = {
        CORRELATION_ID_HEADER: correlation_id,
        "Accept": "application/json",
    }
    if internal_secret is not None:
        headers[INTERNAL_SERVICE_AUTH_HEADER] = internal_service_token(internal_secret)
    try:
        response = httpx.post(
            url,
            json=payload.model_dump(mode="json"),
            headers=headers,
            timeout=httpx.Timeout(timeout_seconds),
        )
    except httpx.TimeoutException as exc:
        raise ApiError(
            status_code=504,
            code=f"{upstream_code}_TIMEOUT",
            message=f"{upstream_name} timed out.",
            retryable=True,
        ) from exc
    except httpx.RequestError as exc:
        raise ApiError(
            status_code=503,
            code=f"{upstream_code}_UNAVAILABLE",
            message=f"{upstream_name} is unavailable.",
            retryable=True,
        ) from exc

    if response.is_error:
        raise ApiError(
            status_code=502,
            code=f"{upstream_code}_ERROR",
            message=f"{upstream_name} returned HTTP {response.status_code}.",
            retryable=response.status_code >= 500 or response.status_code in {408, 429},
        )

    try:
        return response_model.model_validate(response.json())
    except (TypeError, ValueError) as exc:
        raise ApiError(
            status_code=502,
            code=f"{upstream_code}_INVALID_RESPONSE",
            message=f"{upstream_name} returned an invalid response.",
        ) from exc
