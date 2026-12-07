from fastapi import APIRouter, Depends, status, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import date
from pydantic import BaseModel, Field

from core.dependencies import get_db, get_current_user, get_current_admin_user
from modules.users.models import UserModel
from .schemas import Sigsa3Create, Sigsa3Update, Sigsa3Out
from .service import (
    listar_registros as service_listar,
    obtener_registro as service_obtener,
    crear_registro as service_crear,
    actualizar_registro as service_actualizar,
    eliminar_registro as service_eliminar,
    eliminar_por_ids,
    dx_z34,
    dx_z10,
    truncate_tabla,
)

router = APIRouter(
    prefix="/sigsa3",
    tags=["SIGSA-3"],
)


@router.get("/", response_model=List[Sigsa3Out])
def listar(
    personal_salud: Optional[str] = Query(None, max_length=100),
    fecha_consulta: Optional[date] = None,
    fecha_desde: Optional[date] = Query(None, description="Fecha desde (YYYY-MM-DD)"),
    fecha_hasta: Optional[date] = Query(None, description="Fecha hasta (YYYY-MM-DD)"),
    no_historia_clinica: Optional[str] = Query(None, max_length=30),
    nombre_paciente: Optional[str] = Query(None, max_length=150),
    sexo: Optional[str] = Query(None, max_length=1),
    tipo_consulta: Optional[str] = Query(None, max_length=80),
    especialidad_id: Optional[int] = Query(None),
    codigo_cie_10: Optional[str] = Query(None, max_length=30),
    q: Optional[str] = Query(None, max_length=200, description="Búsqueda general"),
    limit: int = Query(100, ge=1, le=500),
    skip: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    return service_listar(
        db=db,
        personal_salud=personal_salud,
        fecha_consulta=fecha_consulta,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        no_historia_clinica=no_historia_clinica,
        nombre_paciente=nombre_paciente,
        sexo=sexo,
        tipo_consulta=tipo_consulta,
        especialidad_id=especialidad_id,
        codigo_cie_10=codigo_cie_10,
        q=q,
        limit=limit,
        skip=skip,
    )


@router.get("/dx/z34")
def diag_z34(
    desde: date = Query(..., description="Fecha inicio (YYYY-MM-DD)"),
    hasta: date = Query(..., description="Fecha fin (YYYY-MM-DD)"),
    tipo_consulta: Optional[str] = Query(None, max_length=80, description="Filtrar por tipo de consulta"),
    sexo: Optional[str] = Query(None, max_length=1, description="Filtrar por sexo (M/F)"),
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    return dx_z34(db, desde.isoformat(), hasta.isoformat(), tipo_consulta=tipo_consulta, sexo=sexo)


@router.get("/dx/z10")
def diag_z10(
    desde: date = Query(..., description="Fecha inicio (YYYY-MM-DD)"),
    hasta: date = Query(..., description="Fecha fin (YYYY-MM-DD)"),
    tipo_consulta: Optional[str] = Query(None, max_length=80, description="Filtrar por tipo de consulta"),
    sexo: Optional[str] = Query(None, max_length=1, description="Filtrar por sexo (M/F)"),
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    return dx_z10(db, desde.isoformat(), hasta.isoformat(), tipo_consulta=tipo_consulta, sexo=sexo)


@router.get("/{registro_id}", response_model=Sigsa3Out)
def obtener(
    registro_id: int,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    return service_obtener(registro_id, db)


@router.post("/", response_model=Sigsa3Out, status_code=status.HTTP_201_CREATED)
def crear(
    data: Sigsa3Create,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    return service_crear(data, db)


@router.put("/{registro_id}", response_model=Sigsa3Out)
def actualizar(
    registro_id: int,
    data: Sigsa3Update,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    return service_actualizar(registro_id, data, db)


@router.delete("/{registro_id}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar(
    registro_id: int,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_admin_user),
):
    return service_eliminar(registro_id, db)


class EliminarPorIdsRequest(BaseModel):
    ids: List[int] = Field(..., max_length=5000, description="Lista de IDs a eliminar (máximo 5000)")


@router.post("/eliminar-por-ids")
def eliminar_ids(
    data: EliminarPorIdsRequest,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_admin_user),
):
    return eliminar_por_ids(data.ids, db)


@router.post("/truncate")
def truncar_tabla_endpoint(
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_admin_user),
):
    return truncate_tabla(db)
