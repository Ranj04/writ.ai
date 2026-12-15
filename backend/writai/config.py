from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values, find_dotenv, load_dotenv


def _load_env() -> str:
    """Load the `.env` an operator would expect: the one where they are standing.

    Bare `load_dotenv()` resolves the file by walking up from **this file**, not
    from the working directory. Once the package is installed into a venv that
    lives in a different checkout, that search never reaches the operator's tree
    — it walked past `/…/writai-verify/` and returned nothing while a fully
    populated `.env` sat in the cwd.

    That failure is silent and it reads as reassuring: `writai doctor` reports
    every integration `[ ---- ] not configured` and exits 0, which looks like a
    clean preflight and proves nothing. It is exactly the "looks identical to
    working" failure this project keeps having to design against, so the cwd is
    tried first and the package-relative search is kept only as a fallback.
    """

    found = find_dotenv(usecwd=True) or find_dotenv()
    if found:
        load_dotenv(found)
    return found


DOTENV_PATH = _load_env()
# Fail closed: with no WRITAI_ENV in the shell or in `.env`, a process is treated as a
# production deployment, so the secret guards below are on. The local entry points
# (`make demo`, `make stack`, `make authority|agent|executor`, scripts/run_*.sh, the
# scripts/demo/ harness and the test suite) set WRITAI_DEFAULT_ENV=development, which
# applies only when WRITAI_ENV itself is absent: an explicit WRITAI_ENV, including one
# from `.env`, always wins.
DEFAULT_ENVIRONMENT = "production"


def _resolve_environment() -> str:
    explicit = (os.getenv("WRITAI_ENV") or "").strip()
    if explicit:
        return explicit
    local_default = (os.getenv("WRITAI_DEFAULT_ENV") or "").strip()
    return local_default or DEFAULT_ENVIRONMENT


_ENVIRONMENT = _resolve_environment()
_GRAPH_BACKEND = os.getenv("WRITAI_GRAPH_BACKEND", "memory")
DEFAULT_AUTHORITY_THRESHOLD = 0.75
DEFAULT_GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
DEFAULT_VENICE_BASE_URL = "https://api.venice.ai/api/v1"
DEFAULT_VENICE_MODEL = "openai-gpt-4o-mini-2024-07-18"
DEFAULT_HEXCLAVE_API_URL = "https://api.hexclave.com/api/v1"
# The zero-config signing secret. Fine on a demo machine; refused everywhere else by
# `require_production_secrets`, because anyone who has read this file can mint a grant
# with it.
DEFAULT_DEMO_GRANT_SECRET = "writai-local-demo-secret"
# The placeholder `.env.example` published on `main` until 6325d01 emptied it. It is in
# no file the tree ships any more, so the data-driven set below cannot see it, yet every
# `.env` copied before then still holds it. Named here for the same reason as the default.
RETIRED_PUBLISHED_GRANT_SECRET = "replace-this-for-any-shared-demo"
# The one definition of "this is a demo machine". Shared by the demo-reset default and
# the production secret guard so the two can never disagree.
DEMO_ENVIRONMENTS = frozenset({"development", "demo", "local", "test"})
MIN_GRANT_SECRET_LENGTH = 32
_ENV_EXAMPLE_PATH = Path(__file__).resolve().parents[2] / ".env.example"


def _published_placeholder_secrets(example: Path = _ENV_EXAMPLE_PATH) -> frozenset[str]:
    """Every value this repository itself publishes for a secret-bearing variable.

    Derived from `.env.example` rather than hand-maintained, so a placeholder added
    there is refused by `require_production_secrets` the moment it is documented.
    An installed wheel carries no `.env.example`; the demo default and the retired
    placeholder are refused there all the same.
    """

    published = {DEFAULT_DEMO_GRANT_SECRET, RETIRED_PUBLISHED_GRANT_SECRET}
    if example.is_file():
        for name, value in dotenv_values(example).items():
            if value and value.strip() and name.endswith(("_SECRET", "_KEY")):
                published.add(value.strip())
    return frozenset(published)


PUBLISHED_PLACEHOLDER_SECRETS = _published_placeholder_secrets()


def _env_flag(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _default_demo_reset_enabled(environment: str, graph_backend: str) -> bool:
    """Keep the memory demo zero-config without defaulting remote stores to destructive writes."""

    return (
        graph_backend.strip().lower() == "memory"
        and environment.strip().lower() in DEMO_ENVIRONMENTS
    )


@dataclass(frozen=True)
class Settings:
    env: str = _ENVIRONMENT
    demo_reset_enabled: bool = _env_flag(
        "WRITAI_DEMO_RESET_ENABLED",
        _default_demo_reset_enabled(_ENVIRONMENT, _GRAPH_BACKEND),
    )
    graph_backend: str = _GRAPH_BACKEND
    # `or`, not a default argument: a copied .env.example leaves this set-but-empty, and
    # an empty HMAC key is rejected by GrantSigner. Outside a demo environment the
    # fallback is then refused by `require_production_secrets`.
    grant_secret: str = os.getenv("WRITAI_GRANT_SECRET") or DEFAULT_DEMO_GRANT_SECRET
    grant_ttl_seconds: int = int(os.getenv("WRITAI_GRANT_TTL_SECONDS", "3600"))
    authority_threshold: float = float(
        os.getenv("WRITAI_AUTHORITY_THRESHOLD", str(DEFAULT_AUTHORITY_THRESHOLD))
    )
    # Normalized like the other base URLs below: every caller appends "/path", so a
    # configured trailing slash would produce "//path" and 404 every service call.
    authority_url: str = os.getenv(
        "WRITAI_AUTHORITY_URL", "http://localhost:8001"
    ).rstrip("/")
    agent_url: str = os.getenv("WRITAI_AGENT_URL", "http://localhost:8002").rstrip("/")
    executor_url: str = os.getenv(
        "WRITAI_EXECUTOR_URL", "http://localhost:8003"
    ).rstrip("/")
    service_timeout_seconds: float = float(os.getenv("WRITAI_SERVICE_TIMEOUT_SECONDS", "5"))
    log_level: str = os.getenv("WRITAI_LOG_LEVEL", "INFO")
    # The public intake limiter is per uvicorn worker: N workers allow N x this value.
    rate_limit_enabled: bool = _env_flag("WRITAI_RATE_LIMIT_ENABLED", True)
    public_intake_rate_limit_per_minute: int = int(
        os.getenv("WRITAI_PUBLIC_INTAKE_RATE_LIMIT_PER_MINUTE", "60")
    )
    execution_provider: str = os.getenv("WRITAI_EXECUTION_PROVIDER", "fixture").strip().lower()
    # A .json suffix selects the legacy JsonFileLiveWorkspaceRepository; any other suffix
    # selects the SQLite store, which migrates an existing sibling .json store on first start.
    workspace_store: str = os.getenv(
        "WRITAI_WORKSPACE_STORE",
        ".writai/live-workspaces.sqlite3",
    )
    # Upper bound on live per-workspace authority contexts held in memory at once.
    max_authority_contexts: int = int(os.getenv("WRITAI_MAX_AUTHORITY_CONTEXTS", "256"))
    neo4j_uri: str = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    neo4j_username: str = os.getenv("NEO4J_USERNAME", "neo4j")
    neo4j_password: str = os.getenv("NEO4J_PASSWORD", "writai-demo")
    neo4j_database: str = os.getenv("NEO4J_DATABASE", "neo4j")
    gemini_api_key: str | None = os.getenv("GEMINI_API_KEY") or None
    gemini_model: str = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
    gemini_base_url: str = os.getenv("GEMINI_BASE_URL", DEFAULT_GEMINI_BASE_URL).rstrip("/")
    gemini_timeout_seconds: float = float(os.getenv("GEMINI_TIMEOUT_SECONDS", "30"))
    gemini_max_output_tokens: int = int(os.getenv("GEMINI_MAX_OUTPUT_TOKENS", "2048"))
    # Extraction provider: fixture | gemini | venice. Venice speaks the OpenAI-compatible
    # API, so LLM_MODEL/LLM_BACKUP_MODEL are Venice model slugs. LLM_TIMEOUT_MS is in
    # milliseconds to match the vendor's own naming; it is normalised to seconds here.
    llm_provider: str = os.getenv("LLM_PROVIDER", "fixture").strip().lower()
    venice_api_key: str | None = os.getenv("VENICE_API_KEY") or None
    llm_base_url: str = os.getenv("LLM_BASE_URL", DEFAULT_VENICE_BASE_URL).rstrip("/")
    llm_model: str = os.getenv("LLM_MODEL", DEFAULT_VENICE_MODEL)
    llm_backup_model: str | None = os.getenv("LLM_BACKUP_MODEL") or None
    llm_timeout_seconds: float = float(os.getenv("LLM_TIMEOUT_MS", "12000")) / 1000.0
    callwright_api_key: str | None = os.getenv("CALLWRIGHT_API_KEY") or None
    callwright_base_url: str = os.getenv(
        "CALLWRIGHT_BASE_URL",
        "https://api.voygr.tech",
    ).rstrip("/")
    callwright_demo_phone_number: str | None = os.getenv("CALLWRIGHT_DEMO_PHONE_NUMBER") or None
    callwright_timeout_seconds: float = float(os.getenv("CALLWRIGHT_TIMEOUT_SECONDS", "15"))
    callwright_attempt_store: str = os.getenv(
        "CALLWRIGHT_ATTEMPT_STORE",
        ".writai/callwright-attempts.json",
    )
    callwright_poll_interval_seconds: float = float(
        os.getenv("CALLWRIGHT_POLL_INTERVAL_SECONDS", "2")
    )
    callwright_max_poll_seconds: float = float(os.getenv("CALLWRIGHT_MAX_POLL_SECONDS", "30"))
    callwright_live_calls_enabled: bool = _env_flag(
        "CALLWRIGHT_LIVE_CALLS_ENABLED",
        False,
    )
    interrupt_escalation_threshold_seconds: float = float(
        os.getenv("WRITAI_INTERRUPT_ESCALATION_THRESHOLD_SECONDS", "300")
    )
    interrupt_escalation_scan_interval_seconds: float = float(
        os.getenv("WRITAI_INTERRUPT_ESCALATION_SCAN_INTERVAL_SECONDS", "30")
    )
    interrupt_escalation_grant_store: str = os.getenv(
        "WRITAI_INTERRUPT_ESCALATION_GRANT_STORE",
        ".writai/interrupt-escalation-grants.json",
    )
    interrupt_escalation_phone_ref: str = os.getenv(
        "WRITAI_INTERRUPT_ESCALATION_PHONE_REF",
        "demo-venue",
    )
    # Seam keys for both build lanes; names match .env.example. Credentials default
    # to unset and fail closed. The hook's own operational knobs carry working local
    # defaults so enforcement needs no configuration to run.
    composio_api_key: str | None = os.getenv("COMPOSIO_API_KEY") or None
    composio_webhook_secret: str | None = os.getenv("COMPOSIO_WEBHOOK_SECRET") or None
    hexclave_api_url: str = os.getenv(
        "HEXCLAVE_API_URL",
        DEFAULT_HEXCLAVE_API_URL,
    ).rstrip("/")
    hexclave_project_id: str | None = os.getenv("HEXCLAVE_PROJECT_ID") or None
    hexclave_secret_key: str | None = os.getenv("HEXCLAVE_SECRET_SERVER_KEY") or None
    hexclave_team_id: str | None = os.getenv("HEXCLAVE_TEAM_ID") or None
    hexclave_permission_cache_ttl_seconds: float = float(
        os.getenv("HEXCLAVE_PERMISSION_CACHE_TTL_SECONDS", "60")
    )
    hexclave_webhook_secret: str | None = (
        os.getenv("HEXCLAVE_WEBHOOK_SECRET") or None
    )
    hexclave_webhook_evidence_store: str = os.getenv(
        "HEXCLAVE_WEBHOOK_EVIDENCE_STORE",
        ".writai/hexclave-webhook-events.json",
    )
    writai_hook_endpoint: str = os.getenv(
        "WRITAI_HOOK_ENDPOINT",
        "http://localhost:8002/supervisor/sessions",
    ).rstrip("/")
    # Hooks fail OPEN on timeout, so a long timeout silently disables enforcement.
    writai_hook_timeout_seconds: float = float(
        os.getenv("WRITAI_HOOK_TIMEOUT_SECONDS", "3")
    )
    writai_hook_cache_path: str = os.getenv(
        "WRITAI_HOOK_CACHE_PATH",
        ".writai/hook-verdict-cache.json",
    )
    public_base_url: str = os.getenv(
        "WRITAI_PUBLIC_BASE_URL",
        "http://localhost:8001",
    ).rstrip("/")
    approval_link_secret: str | None = (
        os.getenv("WRITAI_APPROVAL_LINK_SECRET") or None
    )
    approval_link_ttl_seconds: int = int(
        os.getenv("WRITAI_APPROVAL_LINK_TTL_SECONDS", "900")
    )
    approval_link_store: str = os.getenv(
        "WRITAI_APPROVAL_LINK_STORE",
        ".writai/approval-link-uses.sqlite3",
    )
    approval_assertion_store: str = os.getenv(
        "WRITAI_APPROVAL_ASSERTION_STORE",
        ".writai/approval-assertion-uses.sqlite3",
    )
    approval_recipient_bindings: str | None = (
        os.getenv("WRITAI_APPROVAL_RECIPIENT_BINDINGS") or None
    )
    ntfy_server: str = os.getenv("NTFY_SERVER", "https://ntfy.sh").rstrip("/")
    ntfy_topic: str | None = os.getenv("NTFY_TOPIC") or None
    ntfy_access_token: str | None = os.getenv("NTFY_ACCESS_TOKEN") or None
    ntfy_private_topic_confirmed: bool = _env_flag(
        "NTFY_PRIVATE_TOPIC_CONFIRMED",
        False,
    )
    pushover_app_token: str | None = os.getenv("PUSHOVER_APP_TOKEN") or None
    pushover_user_key: str | None = os.getenv("PUSHOVER_USER_KEY") or None
    resend_api_key: str | None = os.getenv("RESEND_API_KEY") or None
    email_from: str | None = os.getenv("WRITAI_EMAIL_FROM") or None
    crustdata_api_key: str | None = os.getenv("CRUSTDATA_API_KEY") or None
    crustdata_api_version: str = os.getenv(
        "CRUSTDATA_API_VERSION",
        "2025-11-01",
    )
    crustdata_webhook_bearer: str | None = (
        os.getenv("CRUSTDATA_WEBHOOK_BEARER") or None
    )
    crustdata_replay_bearer: str | None = (
        os.getenv("CRUSTDATA_REPLAY_BEARER") or None
    )
    crustdata_person_identity_bindings: str | None = (
        os.getenv("CRUSTDATA_PERSON_IDENTITY_BINDINGS") or None
    )
    crustdata_capture_dir: str = os.getenv(
        "CRUSTDATA_CAPTURE_DIR",
        ".writai/crustdata-captures",
    )


settings = Settings()


def require_production_secrets(config: Settings | None = None) -> None:
    """Refuse to serve outside a demo environment on the public default signing secret.

    ``grant_secret`` is the HMAC key for every signed grant, the derivation key for
    the internal-service capability, and the seed for every per-workspace context
    secret. On a demo machine the default is what makes a fresh clone run with zero
    configuration; anywhere else it means anyone who has read this repository can mint
    a valid grant. Called at module scope by every service so the process never binds
    a port on the default. A set-but-trivial secret is refused for the same reason.
    """

    active = settings if config is None else config
    if active.env.strip().lower() in DEMO_ENVIRONMENTS:
        return
    generate = 'python3 -c "import secrets;print(secrets.token_urlsafe(48))"'
    # Stripped once, up front: whitespace padding must not manufacture length, and a
    # whitespace-only value is then caught by the length check as the empty string.
    secret = active.grant_secret.strip()
    if secret in PUBLISHED_PLACEHOLDER_SECRETS:
        raise RuntimeError(
            f"WRITAI_ENV={active.env!r} is running on a publicly known placeholder signing "
            f"secret. Set WRITAI_GRANT_SECRET to a private value, for example: {generate}"
        )
    if secret.startswith("#"):
        raise RuntimeError(
            f"WRITAI_ENV={active.env!r} has a WRITAI_GRANT_SECRET that parses as a comment, "
            f"not a secret. Generate one with: {generate}"
        )
    if len(secret) < MIN_GRANT_SECRET_LENGTH:
        raise RuntimeError(
            f"WRITAI_ENV={active.env!r} has a WRITAI_GRANT_SECRET shorter than "
            f"{MIN_GRANT_SECRET_LENGTH} characters. Generate one with: {generate}"
        )
    # The Neo4j password published in docker-compose.yml and .env.example is as public
    # as the demo signing secret: refuse it, or an empty one, when Neo4j holds the graph.
    if active.graph_backend.strip().lower() == "neo4j":
        neo4j_password = active.neo4j_password.strip()
        if not neo4j_password or neo4j_password == DEFAULT_NEO4J_PASSWORD:
            raise RuntimeError(
                f"WRITAI_ENV={active.env!r} uses the Neo4j graph backend with the published "
                f"default or an empty NEO4J_PASSWORD. Set a private one, for example: "
                f"{generate}"
            )


# Matches the `Settings.neo4j_password` default, docker-compose.yml and .env.example.
# Defined after the guard so the line citations of everything above stay stable.
DEFAULT_NEO4J_PASSWORD = "writai-demo"
