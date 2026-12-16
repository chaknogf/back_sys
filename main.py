"""Configura la aplicación FastAPI, sus routers y servicios compartidos."""

import os
import logging
from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI
import uvicorn
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import RedirectResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from sqlalchemy import text

from core.config import REDIS_URL, ENVIRONMENT
from core.database import engine, verificar_conexion
from core.exceptions import register_exception_handlers
from core.limiter import limiter
from fastapi_cache import FastAPICache
from fastapi_cache.backends.inmemory import InMemoryBackend
from modules.audit_log.middleware import AuditClientIPMiddleware


logger = logging.getLogger("main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        verificar_conexion()
        logger.info("Conexión a PostgreSQL verificada")
    except Exception as e:
        if ENVIRONMENT == "production":
            logger.error("No se pudo conectar a PostgreSQL al arrancar: %s", e)
            raise
        logger.warning(
            "PostgreSQL no disponible al arrancar (dev/tests): %s", e
        )

    if REDIS_URL:
        try:
            from fastapi_cache.backends.redis import RedisBackend
            import redis.asyncio as aioredis
            r = aioredis.from_url(REDIS_URL)
            await r.ping()
            FastAPICache.init(RedisBackend(r), prefix="fah-cache")
            logger.info("Caché compartida inicializada en Redis")
        except Exception as e:
            if ENVIRONMENT == "production":
                logger.error(
                    "Redis no responde en producción (%s). Se arranca en modo "
                    "degradado: caché y rate limit en memoria por worker. "
                    "Revise REDIS_URL y el estado del servicio Redis.",
                    e,
                )
            else:
                logger.warning(
                    "Redis no disponible, caché en memoria (solo dev): %s", e
                )
    else:
        if ENVIRONMENT == "production":
            logger.warning(
                "REDIS_URL no configurada en producción: la caché será local al "
                "worker y no se compartirá entre réplicas."
            )
    yield
    # No se limpia la caché al apagar: con almacenamiento compartido (Redis) un
    # reinicio de un worker borraría la caché de todas las réplicas.
    engine.dispose()


FastAPICache.init(InMemoryBackend(), prefix="fah-cache")

from modules.auth.router import router as auth_router
from modules.users.router import router as users_router
from modules.pacientes.router import router as pacientes_router
from modules.pacientes.duplicados_router import router as duplicados_router
from modules.pacientes.merge_router import router as merge_router
from modules.pacientes.recien_nacido_router import router as recien_nacido_router
from modules.consultas.router import router as consultas_router
from modules.ciclos.router import router as ciclos_router
from modules.citas.router import router as citas_router
from modules.personal_atencion.router import router as personal_atencion_router
from modules.nacimientos_legacy.router import router as nacimientos_legacy_router
from modules.constancias_nacimiento.router import router as constancias_nacimiento_router
from modules.expediente.router import router as expediente_router
from modules.municipios.router import router as municipios_router
from modules.paises_iso.router import router as paises_router
from modules.renap.router import router as renap_router
from modules.totales.router import router as totales_router
from modules.prestamos.router import router as prestamos_router
from modules.procedimientos.router import router as procedimientos_router
from modules.catalogo_procedimientos.router import router as catalogo_procedimientos_router
from modules.catalogo_procedimientos.router import router_areas as areas_cuerpo_router
from modules.eventos.router import router as eventos_router
from modules.estadisticas.router import router as estadisticas_router
from modules.audit_log.router import router as audit_log_router
from modules.encamamiento.router import router as encamamiento_router
from modules.censo_camas.router import router as censo_camas_router
from modules.nacimientos.router import router as nacimientos_router
from modules.sigsa3.router import router as sigsa3_router
from modules.sigsa3.gestor_router import router as sigsa3_gestor_router
from modules.sigsa3_registros.router import router as sigsa3_registros_router
from modules.personal_salud.router import router as personal_salud_router
from modules.cie10.router import router as cie10_router
from modules.defunciones.router import router as defunciones_router
from modules.chat.router import router as chat_router
from modules.agente.router import router as agente_router
from modules.especialidades.router import router as especialidades_router
from modules.quirofano.router import router as quirofano_router
from modules.variables.router import router as variables_router
from modules.insumos.router import router as insumos_router
from modules.insumos.kardexa_router import router as kardexa_insumos_router
from modules.archivo_cajas.router import router as archivo_cajas_router
from modules.std_reportes.router import router as std_reportes_router

from core.security import write_guard as _write_guard

app = FastAPI(
    lifespan=lifespan,
    title="Hospital General Tipo I de Tecpán - Sistema FAH",
    version="3.0.0",
    description="""
    **Sistema de Gestión Hospitalaria**

    Características:

    - Expediente Único Electrónico
    - Dashboard en tiempo real
    - Autenticación JWT + Argon2
    - 100% desarrollado en Guatemala
    - Desarrollado por Ronald Chacón  www.ronchak.dev
    """,
    contact={
        "name": "Departamento de Registros Médicos y Estadísticas - Hospital General Tipo I de Tecpán Guatemala",
        "email": "chaknogf@gmail.com",
    },
    license_info={
        "name": "Ronald Chacón",
        "url": "https://www.ronchak.dev",
        "para": "Hospital General Tipo I de Tecpán Guatemala"
    },
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    root_path="/fah",
    # RBAC global: POST/PUT/PATCH/DELETE exigen rol con nivel de escritura
    # (admin/editor/regular). Los GET quedan abiertos al rol read_only.
    dependencies=[Depends(_write_guard)],
)

app.state.limiter = limiter  # shared instance from core/limiter.py
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

register_exception_handlers(app)


@app.get("/health")
def health():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected"}
    except Exception as e:
        return {"status": "error", "database": str(e)}


# CORS: orígenes específicos desde .env (separados por coma)
origins_str = os.getenv("CORS_ORIGINS", "http://localhost:4200,http://localhost:3000")
ALLOWED_ORIGINS = [o.strip().rstrip("/") for o in origins_str.split(",") if o.strip()]

# En desarrollo el dev server de Angular (qr_data/hospital3) puede tomar
# cualquier puerto libre (p. ej. http://localhost:62555), correr sobre una IP de
# LAN que no está en rangos privados (p. ej. 192.88.1.117) y además se prueba
# desde el celular al escanear un QR. Aceptamos cualquier origen `http` (los dev
# servers no usan TLS) y cualquier host local/privado; en producción solo valen
# los orígenes explícitos de CORS_ORIGINS.
CORS_ORIGIN_REGEX = None
if ENVIRONMENT != "production":
    CORS_ORIGIN_REGEX = (
        r"^(http://[^/]+(:\d{1,5})?|https?://("
        r"localhost|127\.0\.0\.1|\[::1\]|"
        r"10\.\d{1,3}\.\d{1,3}\.\d{1,3}|"
        r"192\.168\.\d{1,3}\.\d{1,3}|"
        r"172\.(1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}"
        r")(:\d{1,5})?)$"
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_origin_regex=CORS_ORIGIN_REGEX,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(AuditClientIPMiddleware)
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=os.getenv("ALLOWED_HOSTS", "*").split(","),
)

app.include_router(auth_router)
app.include_router(users_router)
app.include_router(pacientes_router)
app.include_router(duplicados_router)
app.include_router(merge_router)
app.include_router(recien_nacido_router)
app.include_router(consultas_router)
app.include_router(ciclos_router)
app.include_router(citas_router)
app.include_router(personal_atencion_router)
app.include_router(nacimientos_legacy_router)
app.include_router(constancias_nacimiento_router)
app.include_router(expediente_router)
app.include_router(municipios_router)
app.include_router(paises_router)
app.include_router(renap_router)
app.include_router(totales_router)
app.include_router(prestamos_router)
app.include_router(procedimientos_router)
app.include_router(catalogo_procedimientos_router)
app.include_router(areas_cuerpo_router)
app.include_router(eventos_router)
app.include_router(estadisticas_router)
app.include_router(audit_log_router)
app.include_router(encamamiento_router)
app.include_router(censo_camas_router)
app.include_router(nacimientos_router)
app.include_router(personal_salud_router)
app.include_router(sigsa3_gestor_router)
app.include_router(sigsa3_router)
app.include_router(sigsa3_registros_router)
app.include_router(cie10_router)
app.include_router(defunciones_router)
app.include_router(chat_router)
app.include_router(agente_router)
app.include_router(especialidades_router)
app.include_router(quirofano_router)
app.include_router(variables_router)
app.include_router(insumos_router)
# Contrato aislado para Kardexa (mismo dominio, prefijo propio). No reemplaza /insumos.
app.include_router(kardexa_insumos_router)
app.include_router(archivo_cajas_router)
app.include_router(std_reportes_router)


@app.get("/", include_in_schema=False)
async def redirect_to_docs():
    return RedirectResponse(url="/docs")
