"""CRUD de las tablas STD (reportes estadísticos mensuales).

Cada tabla expone su propia colección:

    GET    /std-reportes/{recurso}
    GET    /std-reportes/{recurso}/{id}
    POST   /std-reportes/{recurso}
    PUT    /std-reportes/{recurso}/{id}
    DELETE /std-reportes/{recurso}/{id}

Los listados aceptan `anio`, `mes`, `tipo`, `q`, `skip` y `limit`. `tipo` solo
aplica a las tablas que tienen columna `tipo_*`; `q` busca en texto y dentro de
las columnas JSONB.
"""

from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from core.database import get_db
from core.security import get_current_admin_user, get_current_user
from modules.users.models import UserModel

from . import schemas, service
from .service import StdTableSpec


class StdListParams:
    """Filtros y paginación comunes a todas las colecciones STD."""

    def __init__(
        self,
        anio: Optional[int] = Query(None, ge=1900, le=2100, description="Año del reporte"),
        mes: Optional[int] = Query(None, ge=1, le=12, description="Mes del reporte (1-12)"),
        tipo: Optional[str] = Query(
            None,
            max_length=120,
            description="Filtro exacto por tipo_anestesia o tipo_estudio, según la tabla",
        ),
        q: Optional[str] = Query(
            None,
            max_length=200,
            description="Búsqueda parcial en columnas de texto y JSONB",
        ),
        skip: int = Query(0, ge=0),
        limit: int = Query(50, ge=1, le=500),
    ):
        self.anio = anio
        self.mes = mes
        self.tipo = tipo
        self.q = q
        self.skip = skip
        self.limit = limit


base_router = APIRouter(prefix="/std-reportes", tags=["Reportes STD"])


@base_router.get("", response_model=list[schemas.StdTablaInfo])
def catalogo(
    db: Session = Depends(get_db),
    _: UserModel = Depends(get_current_user),
):
    """Lista las tablas STD disponibles, sus columnas, filtros y total de filas."""
    return service.catalogo(db)


def _build_router(spec: StdTableSpec) -> APIRouter:
    """Genera las cinco rutas CRUD de una tabla con sus schemas propios."""
    router = APIRouter(prefix=f"/std-reportes/{spec.recurso}", tags=["Reportes STD"])

    def listar(
        params: StdListParams = Depends(),
        db: Session = Depends(get_db),
        _: UserModel = Depends(get_current_user),
    ):
        total, registros = service.listar(
            db,
            spec,
            anio=params.anio,
            mes=params.mes,
            tipo=params.tipo,
            q=params.q,
            skip=params.skip,
            limit=params.limit,
        )
        return spec.list_response(
            total=total,
            registros=[spec.schema_out.model_validate(r) for r in registros],
        )

    router.add_api_route(
        "",
        listar,
        methods=["GET"],
        response_model=spec.list_response,
        summary=f"Listar {spec.tabla}",
        name=f"{spec.recurso}_listar",
    )

    def estadisticas(
        anio: Optional[int] = Query(None, ge=1900, le=2100),
        mes: Optional[int] = Query(None, ge=1, le=12),
        tipo: Optional[str] = Query(None, max_length=120),
        db: Session = Depends(get_db),
        _: UserModel = Depends(get_current_user),
    ):
        return service.estadisticas(db, spec, anio=anio, mes=mes, tipo=tipo)

    # Debe registrarse antes de `/{registro_id}` para que "estadisticas" no se
    # interprete como un id.
    router.add_api_route(
        "/estadisticas",
        estadisticas,
        methods=["GET"],
        response_model=schemas.StdEstadisticasOut,
        summary=f"Totales agregados de {spec.tabla}",
        name=f"{spec.recurso}_estadisticas",
    )

    def obtener(
        registro_id: int,
        db: Session = Depends(get_db),
        _: UserModel = Depends(get_current_user),
    ):
        return service.obtener(db, spec, registro_id)

    router.add_api_route(
        "/{registro_id}",
        obtener,
        methods=["GET"],
        response_model=spec.schema_out,
        summary=f"Obtener un registro de {spec.tabla}",
        name=f"{spec.recurso}_obtener",
    )

    def crear(
        data,
        db: Session = Depends(get_db),
        _: UserModel = Depends(get_current_user),
    ):
        return service.crear(db, spec, data)

    crear.__annotations__["data"] = spec.schema_in
    router.add_api_route(
        "",
        crear,
        methods=["POST"],
        response_model=spec.schema_out,
        status_code=status.HTTP_201_CREATED,
        summary=f"Crear un registro en {spec.tabla}",
        name=f"{spec.recurso}_crear",
    )

    def actualizar(
        registro_id: int,
        data,
        db: Session = Depends(get_db),
        _: UserModel = Depends(get_current_user),
    ):
        return service.actualizar(db, spec, registro_id, data)

    actualizar.__annotations__["data"] = spec.schema_in
    router.add_api_route(
        "/{registro_id}",
        actualizar,
        methods=["PUT"],
        response_model=spec.schema_out,
        summary=f"Actualizar un registro de {spec.tabla}",
        name=f"{spec.recurso}_actualizar",
    )

    def eliminar(
        registro_id: int,
        db: Session = Depends(get_db),
        _: UserModel = Depends(get_current_admin_user),
    ):
        return service.eliminar(db, spec, registro_id)

    router.add_api_route(
        "/{registro_id}",
        eliminar,
        methods=["DELETE"],
        status_code=status.HTTP_204_NO_CONTENT,
        summary=f"Eliminar un registro de {spec.tabla}",
        name=f"{spec.recurso}_eliminar",
    )

    return router


router = APIRouter()
router.include_router(base_router)
for _spec in service.SPECS:
    router.include_router(_build_router(_spec))
