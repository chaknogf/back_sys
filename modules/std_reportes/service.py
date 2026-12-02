"""Lógica genérica del CRUD de tablas STD.

Las once tablas comparten el mismo contrato (id + período + detalle JSONB),
aunque cambian sus columnas. En vez de repetir once servicios, cada tabla se
describe con un `StdTableSpec` y estas funciones operan sobre esa descripción.
"""

from dataclasses import dataclass
from typing import Optional, TypeVar

from fastapi import HTTPException, status
from pydantic import BaseModel
from sqlalchemy import Text, cast, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import models, schemas

ModelT = TypeVar("ModelT")


@dataclass(frozen=True)
class StdTableSpec:
    recurso: str
    model: type
    schema_in: type[BaseModel]
    schema_out: type[BaseModel]
    json_fields: tuple[str, ...] = ()
    text_fields: tuple[str, ...] = ()
    tipo_field: Optional[str] = None
    has_periodo: bool = True

    @property
    def tabla(self) -> str:
        return self.model.__tablename__

    @property
    def list_response(self) -> type[BaseModel]:
        return schemas.StdListResponse[self.schema_out]


SPECS: tuple[StdTableSpec, ...] = (
    StdTableSpec(
        recurso="aliemntacion",
        model=models.StdAliemntacionModel,
        schema_in=schemas.StdAliemntacionIn,
        schema_out=schemas.StdAliemntacionOut,
        json_fields=("raciones",),
    ),
    StdTableSpec(
        recurso="anestesias",
        model=models.StdAnestesiasModel,
        schema_in=schemas.StdAnestesiasIn,
        schema_out=schemas.StdAnestesiasOut,
        json_fields=("otros_datos",),
        text_fields=("tipo_anestesia", "masculino", "femenino"),
        tipo_field="tipo_anestesia",
    ),
    StdTableSpec(
        recurso="enfermeria",
        model=models.StdEnfermeriaModel,
        schema_in=schemas.StdEnfermeriaIn,
        schema_out=schemas.StdEnfermeriaOut,
        json_fields=("zinc", "producciones"),
        has_periodo=False,
    ),
    StdTableSpec(
        recurso="estudios",
        model=models.StdEstudiosModel,
        schema_in=schemas.StdEstudiosIn,
        schema_out=schemas.StdEstudiosOut,
        json_fields=("otros_datos",),
        text_fields=("tipo_estudio", "masculino", "femenino"),
        tipo_field="tipo_estudio",
    ),
    StdTableSpec(
        recurso="farmacia",
        model=models.StdFarmaciaModel,
        schema_in=schemas.StdFarmaciaIn,
        schema_out=schemas.StdFarmaciaOut,
        json_fields=(
            "controlados",
            "planificacion_familiar",
            "requisiciones",
            "servicios_despachados",
        ),
    ),
    StdTableSpec(
        recurso="laboratorio",
        model=models.StdLaboratorioModel,
        schema_in=schemas.StdLaboratorioIn,
        schema_out=schemas.StdLaboratorioOut,
        json_fields=(
            "centro_transfunsional",
            "resumen_laboratorios",
            "pruebas_no_reclamadas",
            "bacterologia",
            "reactivos",
            "sigsa_6",
        ),
    ),
    StdTableSpec(
        recurso="metas-fisicas",
        model=models.StdMetasFisicasModel,
        schema_in=schemas.StdMetasFisicasIn,
        schema_out=schemas.StdMetasFisicasOut,
        json_fields=("programa13", "programa14", "programa15", "programa16"),
    ),
    StdTableSpec(
        recurso="productos-afines",
        model=models.StdProductosAfinesModel,
        schema_in=schemas.StdProductosAfinesIn,
        schema_out=schemas.StdProductosAfinesOut,
        json_fields=("requisiciones", "servicios_despachados"),
    ),
    StdTableSpec(
        recurso="rayosx",
        model=models.StdRayosxModel,
        schema_in=schemas.StdRayosxIn,
        schema_out=schemas.StdRayosxOut,
        json_fields=(
            "pacientes_atendidos",
            "estudios_convencionales",
            "estudios_portatiles",
            "otras_variables",
        ),
    ),
    StdTableSpec(
        recurso="servicios-generales",
        model=models.StdServiciosGeneralesModel,
        schema_in=schemas.StdServiciosGeneralesIn,
        schema_out=schemas.StdServiciosGeneralesOut,
        json_fields=(
            "guardiania",
            "jardineria",
            "costureria",
            "lavanderia",
            "intendencia",
            "transportes",
        ),
    ),
    StdTableSpec(
        recurso="trabajo-social",
        model=models.StdTrabajoSocialModel,
        schema_in=schemas.StdTrabajoSocialIn,
        schema_out=schemas.StdTrabajoSocialOut,
        json_fields=("variables",),
    ),
)

SPECS_BY_RECURSO: dict[str, StdTableSpec] = {spec.recurso: spec for spec in SPECS}


def obtener_spec(recurso: str) -> StdTableSpec:
    spec = SPECS_BY_RECURSO.get(recurso)
    if spec is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tabla STD desconocida: {recurso}",
        )
    return spec


def _filtro_texto(value: str):
    return f"%{value}%"


def _query_filtrada(
    db: Session,
    spec: StdTableSpec,
    *,
    anio: Optional[int] = None,
    mes: Optional[int] = None,
    tipo: Optional[str] = None,
    q: Optional[str] = None,
):
    """Construye la consulta con los filtros comunes a listado y estadísticas."""
    query = db.query(spec.model)

    if spec.has_periodo:
        if anio is not None:
            query = query.filter(spec.model.anio == anio)
        if mes is not None:
            query = query.filter(spec.model.mes == mes)
    if tipo and spec.tipo_field:
        query = query.filter(getattr(spec.model, spec.tipo_field) == tipo)

    if q:
        patron = _filtro_texto(q)
        condiciones = [
            getattr(spec.model, campo).ilike(patron)
            for campo in spec.text_fields
            if hasattr(spec.model, campo)
        ]
        condiciones.extend(
            cast(getattr(spec.model, campo), Text).ilike(patron)
            for campo in spec.json_fields
        )
        if condiciones:
            query = query.filter(or_(*condiciones))

    return query


def listar(
    db: Session,
    spec: StdTableSpec,
    *,
    anio: Optional[int] = None,
    mes: Optional[int] = None,
    tipo: Optional[str] = None,
    q: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
) -> tuple[int, list]:
    """Lista filas con filtros opcionales y paginación."""
    query = _query_filtrada(db, spec, anio=anio, mes=mes, tipo=tipo, q=q)
    total = query.count()
    registros = (
        query.order_by(spec.model.id.desc()).offset(skip).limit(limit).all()
    )
    return total, registros


def _numero(valor) -> Optional[float]:
    """Convierte a número los valores sumables; ignora fechas y booleanos."""
    if isinstance(valor, bool) or valor is None:
        return None
    if isinstance(valor, (int, float)):
        return float(valor)
    if isinstance(valor, str):
        texto = valor.strip().replace(",", "")
        if not texto:
            return None
        try:
            return float(texto)
        except ValueError:
            return None
    return None


def _acumular(conceptos: dict, ruta: str, valor: float) -> None:
    item = conceptos.setdefault(ruta, {"total": 0.0, "registros": 0})
    item["total"] += valor
    item["registros"] += 1


def _recorrer_json(conceptos: dict, prefijo: str, valor) -> None:
    """Suma las hojas numéricas de un documento JSONB conservando su ruta."""
    if isinstance(valor, dict):
        for clave, sub in valor.items():
            _recorrer_json(conceptos, f"{prefijo}.{clave}", sub)
    elif isinstance(valor, list):
        for indice, sub in enumerate(valor):
            _recorrer_json(conceptos, f"{prefijo}[{indice}]", sub)
    else:
        numero = _numero(valor)
        if numero is not None:
            _acumular(conceptos, prefijo, numero)


def _conceptos_registro(spec: StdTableSpec, registro) -> dict:
    """Extrae los conceptos sumables de una fila (columnas simples y JSONB)."""
    conceptos: dict = {}
    for columna in spec.model.__table__.columns:
        nombre = columna.name
        if nombre in ("id", "anio", "mes") or nombre == spec.tipo_field:
            continue
        valor = getattr(registro, nombre)
        if nombre in spec.json_fields:
            _recorrer_json(conceptos, nombre, valor)
        else:
            numero = _numero(valor)
            if numero is not None:
                _acumular(conceptos, nombre, numero)
    return conceptos


def estadisticas(
    db: Session,
    spec: StdTableSpec,
    *,
    anio: Optional[int] = None,
    mes: Optional[int] = None,
    tipo: Optional[str] = None,
) -> dict:
    """Agrega los totales del período para alimentar el reporte de cada tabla.

    Recorre las filas filtradas y suma cada hoja numérica (columnas y JSONB),
    agrupando por período y por `tipo` cuando la tabla lo tiene. Es un cálculo
    en Python a propósito: las claves de los JSONB son heterogéneas y estas
    tablas guardan un reporte mensual, no millones de filas.
    """
    filas = (
        _query_filtrada(db, spec, anio=anio, mes=mes, tipo=tipo)
        .order_by(spec.model.id)
        .all()
    )

    conceptos: dict = {}
    periodos: dict = {}
    tipos: dict = {}

    for fila in filas:
        propios = _conceptos_registro(spec, fila)
        for ruta, item in propios.items():
            _acumular(conceptos, ruta, item["total"])

        periodo = (
            (getattr(fila, "anio", None), getattr(fila, "mes", None))
            if spec.has_periodo
            else (None, None)
        )
        bucket = periodos.setdefault(
            periodo, {"registros": 0, "totales": {}}
        )
        bucket["registros"] += 1
        for ruta, item in propios.items():
            bucket["totales"][ruta] = bucket["totales"].get(ruta, 0.0) + item["total"]

        if spec.tipo_field:
            valor = getattr(fila, spec.tipo_field) or "Sin tipo"
            tipos[valor] = tipos.get(valor, 0) + 1

    return {
        "recurso": spec.recurso,
        "tabla": spec.tabla,
        "total_registros": len(filas),
        "conceptos": [
            {"ruta": ruta, "total": item["total"], "registros": item["registros"]}
            for ruta, item in sorted(
                conceptos.items(), key=lambda par: par[1]["total"], reverse=True
            )
        ],
        "por_periodo": [
            {
                "anio": clave[0],
                "mes": clave[1],
                "registros": bucket["registros"],
                "totales": bucket["totales"],
            }
            for clave, bucket in sorted(
                periodos.items(),
                key=lambda par: (par[0][0] or 0, par[0][1] or 0),
            )
        ],
        "por_tipo": [
            {"valor": valor, "registros": total}
            for valor, total in sorted(tipos.items(), key=lambda par: -par[1])
        ],
    }


def obtener(db: Session, spec: StdTableSpec, registro_id: int):
    registro = (
        db.query(spec.model).filter(spec.model.id == registro_id).first()
    )
    if registro is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Registro no encontrado en {spec.tabla}",
        )
    return registro


def crear(db: Session, spec: StdTableSpec, payload: dict):
    data = spec.schema_in.model_validate(payload)
    registro = spec.model(**data.model_dump(exclude_unset=True))
    db.add(registro)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No se pudo crear el registro en {spec.tabla}",
        )
    db.refresh(registro)
    return registro


def actualizar(db: Session, spec: StdTableSpec, registro_id: int, payload: dict):
    registro = obtener(db, spec, registro_id)
    data = spec.schema_in.model_validate(payload)
    for campo, valor in data.model_dump(exclude_unset=True).items():
        setattr(registro, campo, valor)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No se pudo actualizar el registro en {spec.tabla}",
        )
    db.refresh(registro)
    return registro


def eliminar(db: Session, spec: StdTableSpec, registro_id: int) -> None:
    registro = obtener(db, spec, registro_id)
    db.delete(registro)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No se pudo eliminar el registro de {spec.tabla}",
        )
    return None


def catalogo(db: Session) -> list[dict]:
    """Describe las tablas disponibles, sus columnas, filtros y filas actuales."""
    return [
        {
            "recurso": spec.recurso,
            "tabla": spec.tabla,
            "columnas": [col.name for col in spec.model.__table__.columns],
            "filtros": [
                *(["anio", "mes"] if spec.has_periodo else []),
                *(["tipo"] if spec.tipo_field else []),
                "q",
                "skip",
                "limit",
            ],
            "total_registros": db.query(spec.model).count(),
        }
        for spec in SPECS
    ]
