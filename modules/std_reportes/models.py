"""Modelos ORM de las tablas STD (reportes estadísticos mensuales).

Cada tabla `std_*` ya existe en PostgreSQL y guarda el reporte de un servicio
para un período (año/mes) en columnas JSONB. El CRUD vive en `router.py` y
`service.py`; aquí solo se mapean las columnas reales para no duplicar la
definición de las tablas.
"""

from sqlalchemy import Column, Float, Integer, String
from sqlalchemy.dialects.postgresql import JSONB

from core.database import Base


class StdAliemntacionModel(Base):
    """Raciones de alimentación por período (nombre histórico con typo)."""

    __tablename__ = "std_aliemntacion"

    id = Column(Integer, primary_key=True, index=True)
    anio = Column(Integer)
    mes = Column(Integer)
    raciones = Column(JSONB)


class StdAnestesiasModel(Base):
    __tablename__ = "std_anestesias"

    id = Column(Integer, primary_key=True, index=True)
    anio = Column(Integer)
    mes = Column(Integer)
    tipo_anestesia = Column(String)
    masculino = Column(String)
    femenino = Column(String)
    otros_datos = Column(JSONB)


class StdEnfermeriaModel(Base):
    __tablename__ = "std_enfermeria"

    id = Column(Integer, primary_key=True, index=True)
    zinc = Column(JSONB)
    producciones = Column(JSONB)


class StdEstudiosModel(Base):
    __tablename__ = "std_estudios"

    id = Column(Integer, primary_key=True, index=True)
    anio = Column(Integer)
    mes = Column(Integer)
    tipo_estudio = Column(String)
    masculino = Column(String)
    femenino = Column(String)
    otros_datos = Column(JSONB)


class StdFarmaciaModel(Base):
    __tablename__ = "std_farmacia"

    id = Column(Integer, primary_key=True, index=True)
    anio = Column(Integer)
    mes = Column(Integer)
    controlados = Column(JSONB)
    planificacion_familiar = Column(JSONB)
    requisiciones = Column(JSONB)
    servicios_despachados = Column(JSONB)


class StdLaboratorioModel(Base):
    __tablename__ = "std_laboratorio"

    id = Column(Integer, primary_key=True, index=True)
    anio = Column(Integer)
    mes = Column(Integer)
    centro_transfunsional = Column(JSONB)
    resumen_laboratorios = Column(JSONB)
    pruebas_no_reclamadas = Column(JSONB)
    bacterologia = Column(JSONB)
    reactivos = Column(JSONB)
    sigsa_6 = Column(JSONB)


class StdMetasFisicasModel(Base):
    __tablename__ = "std_metas_fisicas"

    id = Column(Integer, primary_key=True, index=True)
    anio = Column(Integer)
    mes = Column(Integer)
    programa13 = Column(JSONB)
    programa14 = Column(JSONB)
    programa15 = Column(JSONB)
    programa16 = Column(JSONB)
    ue = Column(Float)


class StdProductosAfinesModel(Base):
    __tablename__ = "std_productos_afines"

    id = Column(Integer, primary_key=True, index=True)
    anio = Column(Integer)
    mes = Column(Integer)
    requisiciones = Column(JSONB)
    servicios_despachados = Column(JSONB)


class StdRayosxModel(Base):
    __tablename__ = "std_rayosx"

    id = Column(Integer, primary_key=True, index=True)
    anio = Column(Integer)
    mes = Column(Integer)
    pacientes_atendidos = Column(JSONB)
    estudios_convencionales = Column(JSONB)
    estudios_portatiles = Column(JSONB)
    otras_variables = Column(JSONB)


class StdServiciosGeneralesModel(Base):
    __tablename__ = "std_servicios_generales"

    id = Column(Integer, primary_key=True, index=True)
    anio = Column(Integer)
    mes = Column(Integer)
    guardiania = Column(JSONB)
    jardineria = Column(JSONB)
    costureria = Column(JSONB)
    lavanderia = Column(JSONB)
    intendencia = Column(JSONB)
    transportes = Column(JSONB)


class StdTrabajoSocialModel(Base):
    __tablename__ = "std_trabajo_social"

    id = Column(Integer, primary_key=True, index=True)
    anio = Column(Integer)
    mes = Column(Integer)
    variables = Column(JSONB)
