"""Schemas del CRUD de tablas STD (reportes estadísticos mensuales).

Las tablas son heterogéneas y guardan el detalle en JSONB, por eso cada una
tiene su propio esquema. `StdListResponse` es genérico para mantener el mismo
contrato `{total, registros}` que usa el resto de listados del backend.
"""

from typing import Any, Generic, Optional, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class StdBase(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")


class StdPeriodo(StdBase):
    anio: Optional[int] = Field(None, ge=1900, le=2100)
    mes: Optional[int] = Field(None, ge=1, le=12)


class StdListResponse(BaseModel, Generic[T]):
    total: int = Field(..., ge=0)
    registros: list[T]


class StdTablaInfo(BaseModel):
    recurso: str
    tabla: str
    columnas: list[str]
    filtros: list[str]
    total_registros: int = 0


class StdConceptoTotal(StdBase):
    """Total acumulado de un concepto (`campo` o `campo.subcampo`)."""

    ruta: str
    total: float
    registros: int


class StdPeriodoTotal(StdBase):
    anio: Optional[int] = None
    mes: Optional[int] = None
    registros: int
    totales: dict[str, float] = Field(default_factory=dict)


class StdGrupoConteo(StdBase):
    valor: str
    registros: int


class StdEstadisticasOut(StdBase):
    recurso: str
    tabla: str
    total_registros: int
    conceptos: list[StdConceptoTotal]
    por_periodo: list[StdPeriodoTotal]
    por_tipo: list[StdGrupoConteo]


# --- Alimentación ---------------------------------------------------------
class StdAliemntacionIn(StdPeriodo):
    raciones: Optional[Any] = None


class StdAliemntacionOut(StdAliemntacionIn):
    id: int


# --- Anestesias -----------------------------------------------------------
class StdAnestesiasIn(StdPeriodo):
    tipo_anestesia: Optional[str] = None
    masculino: Optional[str] = None
    femenino: Optional[str] = None
    otros_datos: Optional[Any] = None


class StdAnestesiasOut(StdAnestesiasIn):
    id: int


# --- Enfermería -----------------------------------------------------------
class StdEnfermeriaIn(StdBase):
    zinc: Optional[Any] = None
    producciones: Optional[Any] = None


class StdEnfermeriaOut(StdEnfermeriaIn):
    id: int


# --- Estudios -------------------------------------------------------------
class StdEstudiosIn(StdPeriodo):
    tipo_estudio: Optional[str] = None
    masculino: Optional[str] = None
    femenino: Optional[str] = None
    otros_datos: Optional[Any] = None


class StdEstudiosOut(StdEstudiosIn):
    id: int


# --- Farmacia -------------------------------------------------------------
class StdFarmaciaIn(StdPeriodo):
    controlados: Optional[Any] = None
    planificacion_familiar: Optional[Any] = None
    requisiciones: Optional[Any] = None
    servicios_despachados: Optional[Any] = None


class StdFarmaciaOut(StdFarmaciaIn):
    id: int


# --- Laboratorio ----------------------------------------------------------
class StdLaboratorioIn(StdPeriodo):
    centro_transfunsional: Optional[Any] = None
    resumen_laboratorios: Optional[Any] = None
    pruebas_no_reclamadas: Optional[Any] = None
    bacterologia: Optional[Any] = None
    reactivos: Optional[Any] = None
    sigsa_6: Optional[Any] = None


class StdLaboratorioOut(StdLaboratorioIn):
    id: int


# --- Metas físicas --------------------------------------------------------
class StdMetasFisicasIn(StdPeriodo):
    programa13: Optional[Any] = None
    programa14: Optional[Any] = None
    programa15: Optional[Any] = None
    programa16: Optional[Any] = None
    ue: Optional[float] = None


class StdMetasFisicasOut(StdMetasFisicasIn):
    id: int


# --- Productos afines -----------------------------------------------------
class StdProductosAfinesIn(StdPeriodo):
    requisiciones: Optional[Any] = None
    servicios_despachados: Optional[Any] = None


class StdProductosAfinesOut(StdProductosAfinesIn):
    id: int


# --- Rayos X --------------------------------------------------------------
class StdRayosxIn(StdPeriodo):
    pacientes_atendidos: Optional[Any] = None
    estudios_convencionales: Optional[Any] = None
    estudios_portatiles: Optional[Any] = None
    otras_variables: Optional[Any] = None


class StdRayosxOut(StdRayosxIn):
    id: int


# --- Servicios generales --------------------------------------------------
class StdServiciosGeneralesIn(StdPeriodo):
    guardiania: Optional[Any] = None
    jardineria: Optional[Any] = None
    costureria: Optional[Any] = None
    lavanderia: Optional[Any] = None
    intendencia: Optional[Any] = None
    transportes: Optional[Any] = None


class StdServiciosGeneralesOut(StdServiciosGeneralesIn):
    id: int


# --- Trabajo social -------------------------------------------------------
class StdTrabajoSocialIn(StdPeriodo):
    variables: Optional[Any] = None


class StdTrabajoSocialOut(StdTrabajoSocialIn):
    id: int
