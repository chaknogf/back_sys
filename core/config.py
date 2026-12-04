from datetime import timedelta
from zoneinfo import ZoneInfo
from urllib.parse import urlparse
import logging
import os
from dotenv import load_dotenv

load_dotenv(override=True)

logger = logging.getLogger(__name__)

# ── Zona horaria de la aplicación (Guatemala UTC-6) ──
APP_TIMEZONE = ZoneInfo("America/Guatemala")

# ── Entorno de ejecución: "production" activa comprobaciones estrictas ──
ENVIRONMENT = os.getenv("ENVIRONMENT", "development").strip().lower()

SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    raise RuntimeError(
        "SECRET_KEY no configurada. "
        "Copia .env.example a .env y genera una clave con: "
        "python -c \"import secrets; print(secrets.token_hex(32))\""
    )
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))

# URL canónica de producción. Se usa como último recurso para los enlaces de
# correo: un FRONTEND_URL local (localhost/127.0.0.1) nunca debe llegar al
# usuario en un correo de recuperación, ni siquiera en desarrollo.
PRODUCTION_APP_BASE_URL = "https://www.htecpan.com/medicapp"

_LOCAL_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}
# Dominio público de la app. Cualquier URL base sobre este host debe incluir
# el subpath de despliegue (`/medicapp`); si llega sin él (p. ej. porque
# `FRONTEND_URL` se configuró como `https://htecpan.com` para CORS), los
# enlaces de los correos abren la raíz del sitio y no la ruta de la SPA.
_PRODUCTION_HOSTS = {"htecpan.com", "www.htecpan.com"}


def _normalize_base_url(value: str | None) -> str:
    """Quita espacios y barras finales para poder concatenar rutas."""
    return (value or "").strip().rstrip("/")


def _ensure_app_subpath(url: str) -> str:
    """Normaliza las URLs del dominio público a la base canónica de la app.

    `https://htecpan.com`, `https://www.htecpan.com` y sus variantes con o sin
    `/medicapp` se resuelven siempre a ``PRODUCTION_APP_BASE_URL`` para que los
    enlaces de los correos abran la SPA y no la raíz del sitio.
    """
    host = (urlparse(url).hostname or "").lower()
    if host in _PRODUCTION_HOSTS:
        return PRODUCTION_APP_BASE_URL
    return url


def is_local_url(url: str | None) -> bool:
    """True si la URL apunta a loopback/localhost."""
    candidate = (url or "").strip()
    if not candidate:
        return False
    if "://" not in candidate:
        candidate = f"//{candidate}"
    host = (urlparse(candidate).hostname or "").lower()
    return host in _LOCAL_HOSTS or host.endswith(".localhost")


def resolve_app_base_url(
    *,
    explicit_app_base_url: str | None = None,
    frontend_url: str | None = None,
    environment: str | None = None,
) -> str:
    """Resuelve la base de los enlaces enviados por correo.

    Precedencia:
    1. ``APP_BASE_URL`` explícito (en producción se ignora si es local).
    2. ``FRONTEND_URL`` si no es una URL local.
    3. ``PRODUCTION_APP_BASE_URL``.

    ``FRONTEND_URL`` suele apuntar a ``http://localhost:4200`` en desarrollo y
    se usa para CORS; no debe filtrarse a los enlaces de recuperación.
    """
    env = (environment if environment is not None else ENVIRONMENT).strip().lower()
    explicit = _normalize_base_url(explicit_app_base_url)
    frontend = _normalize_base_url(frontend_url)

    if explicit:
        if env == "production" and is_local_url(explicit):
            logger.warning(
                "APP_BASE_URL local (%s) ignorada en producción; usando %s",
                explicit,
                PRODUCTION_APP_BASE_URL,
            )
        else:
            return _ensure_app_subpath(explicit)

    if frontend and not is_local_url(frontend):
        return _ensure_app_subpath(frontend)

    if frontend:
        logger.info(
            "FRONTEND_URL local (%s) ignorada para enlaces de correo; "
            "usando %s",
            frontend,
            PRODUCTION_APP_BASE_URL,
        )

    return PRODUCTION_APP_BASE_URL


# URL del frontend tal como se configuró (para CORS y otros usos). En
# desarrollo puede seguir siendo localhost.
FRONTEND_URL = _normalize_base_url(
    os.getenv("FRONTEND_URL")
) or PRODUCTION_APP_BASE_URL

# Base de los enlaces de la app en correos (sin barra final).
APP_BASE_URL = resolve_app_base_url(
    explicit_app_base_url=os.getenv("APP_BASE_URL"),
    frontend_url=FRONTEND_URL,
)

# ────────────────────────────────
# CONCURRENCIA Y ESCALABILIDAD
# ────────────────────────────────
# Número de workers para producción (uvicorn/gunicorn)
WORKERS_PER_NODE = int(os.getenv("WORKERS", "4"))
# Pool de conexiones por worker (pool_size * workers <= max_connections de PostgreSQL)
# Optimizado 2026-09: pool_size 20→5, max_overflow 40→10.
#  - Antes: 4 workers × (20+40) = hasta 240 conexiones > max_connections(100) → ejército de backends postgres ociosos
#  - Ahora: 4 workers × (5+10)  = hasta 60 conexiones < 100 → dentro de límite sin churn
DB_POOL_SIZE = int(os.getenv("DB_POOL_SIZE", "5"))
DB_MAX_OVERFLOW = int(os.getenv("DB_MAX_OVERFLOW", "10"))
DB_POOL_RECYCLE = int(os.getenv("DB_POOL_RECYCLE", "3600"))

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

MAIL_USERNAME = os.getenv("MAIL_USERNAME")
MAIL_PASSWORD = os.getenv("MAIL_PASSWORD")
# MAIL_FROM = os.getenv("MAIL_FROM", "ticshosptecpan@gmail.com")
MAIL_FROM = os.getenv("MAIL_FROM", "estadisticahosptecpan@gmail.com")
MAIL_PORT = int(os.getenv("MAIL_PORT", "587"))
MAIL_SERVER = os.getenv("MAIL_SERVER", "smtp.gmail.com")
MAIL_TLS = os.getenv("MAIL_TLS", "true").lower() == "true"
MAIL_SSL = os.getenv("MAIL_SSL", "false").lower() == "true"

CIE10_LLM_API_KEY = os.getenv("CIE10_LLM_API_KEY", "")
CIE10_LLM_MODEL = os.getenv("CIE10_LLM_MODEL", "phi3:mini")
CIE10_LLM_PROVIDER = os.getenv("CIE10_LLM_PROVIDER", "ollama")
CIE10_LLM_BASE_URL = os.getenv("CIE10_LLM_BASE_URL", "https://api.openai.com/v1")

# Chat Inteligente (NL→SQL)
CHAT_LLM_API_KEY = os.getenv("CHAT_LLM_API_KEY", "")
CHAT_LLM_MODEL = os.getenv("CHAT_LLM_MODEL", "phi3:mini")
CHAT_LLM_PROVIDER = os.getenv("CHAT_LLM_PROVIDER", "ollama")
CHAT_LLM_BASE_URL = os.getenv("CHAT_LLM_BASE_URL", "https://api.openai.com/v1")

# Usuario read-only para chat (opcional, misma DB si no se configura)
POSTGRES_RO_USER = os.getenv("POSTGRES_RO_USER", "")
POSTGRES_RO_PASSWORD = os.getenv("POSTGRES_RO_PASSWORD", "")

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")

# Opencode server (gateway a modelos como Claude, GPT, Zen, etc.)
OPENCODE_SERVER_URL = os.getenv("OPENCODE_SERVER_URL", "http://127.0.0.1:4096")
OPENCODE_SERVER_PASSWORD = os.getenv("OPENCODE_SERVER_PASSWORD", "")

