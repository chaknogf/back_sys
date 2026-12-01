"""Lógica del archivo de cajas: códigos estables y contenido editable."""

import secrets
from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.config import APP_TIMEZONE
from .models import ArchivoCajaModel
from .schemas import ArchivoCajaCreate, ArchivoCajaUpdate


def _anio() -> int:
    """Año correlativo en la zona horaria de la app (Guatemala)."""
    return datetime.now(APP_TIMEZONE).year


def _siguiente_codigo(db: Session) -> str:
    """Correlativo anual `CAJA-YYYY-NNNNNN` basado en el último registrado."""
    anio = _anio()
    prefijo = f"CAJA-{anio}-"
    ultimo = (
        db.query(ArchivoCajaModel.codigo)
        .filter(ArchivoCajaModel.codigo.like(f"{prefijo}%"))
        .order_by(ArchivoCajaModel.codigo.desc())
        .first()
    )
    consecutivo = 1
    if ultimo and ultimo[0]:
        try:
            consecutivo = int(ultimo[0].rsplit("-", 1)[-1]) + 1
        except ValueError:
            consecutivo = 1
    return f"{prefijo}{consecutivo:06d}"


def obtener(db: Session, caja_id: int) -> ArchivoCajaModel:
    reg = db.query(ArchivoCajaModel).filter(ArchivoCajaModel.id == caja_id).first()
    if not reg:
        raise HTTPException(status_code=404, detail="Caja no encontrada")
    return reg


def obtener_publico(db: Session, token_publico: str) -> ArchivoCajaModel:
    reg = (
        db.query(ArchivoCajaModel)
        .filter(
            ArchivoCajaModel.token_publico == token_publico,
            ArchivoCajaModel.activo.is_(True),
        )
        .first()
    )
    if not reg:
        raise HTTPException(status_code=404, detail="Caja no encontrada")
    return reg


def listar(db: Session, skip: int = 0, limit: int = 100) -> dict:
    query = db.query(ArchivoCajaModel).filter(ArchivoCajaModel.activo.is_(True))
    total = query.count()
    items = (
        query.order_by(ArchivoCajaModel.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return {"total": total, "items": items}


def crear(db: Session, data: ArchivoCajaCreate) -> ArchivoCajaModel:
    """Crea la caja con código correlativo y token opaco; reintenta colisiones."""
    for _intentos in range(3):
        reg = ArchivoCajaModel(
            codigo=_siguiente_codigo(db),
            token_publico=secrets.token_urlsafe(24),
            titulo=data.titulo,
            contenido=data.contenido,
            activo=True,
        )
        db.add(reg)
        try:
            db.commit()
            db.refresh(reg)
            return reg
        except IntegrityError:
            db.rollback()

    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="No se pudo asignar un código de caja único. Intente nuevamente.",
    )


def actualizar(
    db: Session, caja_id: int, data: ArchivoCajaUpdate
) -> ArchivoCajaModel:
    """Actualiza texto solamente: `codigo` y `token_publico` quedan intactos."""
    reg = obtener(db, caja_id)
    cambios = data.model_dump(exclude_unset=True, exclude={"codigo", "token_publico"})
    for campo in ("titulo", "contenido"):
        if campo not in cambios:
            continue
        valor = cambios[campo]
        if valor is not None and not valor.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"{campo} no puede estar vacío",
            )
        setattr(reg, campo, valor.strip() if isinstance(valor, str) else valor)

    db.commit()
    db.refresh(reg)
    return reg
