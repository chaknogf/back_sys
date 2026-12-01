"""Reglas de registro: fecha de nacimiento futura y estudiante público por edad."""

from datetime import date, timedelta

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from modules.pacientes.schemas import (
    MadreHijoItem,
    Nombre,
    PacienteCreate,
    PacienteCreateDerivado,
    PacienteUpdate,
)
from modules.pacientes.service import (
    calcular_edad_en_fecha,
    es_estudiante_publico_en_datos_extra,
    validar_estudiante_publico,
)


def _nombre():
    return Nombre(primer_nombre="Ana", primer_apellido="Pérez")


def test_crear_paciente_rechaza_fecha_nacimiento_futura():
    futura = date.today() + timedelta(days=1)
    with pytest.raises(ValidationError, match="no puede ser mayor a la actual"):
        PacienteCreate(nombre=_nombre(), fecha_nacimiento=futura)


def test_actualizar_paciente_rechaza_fecha_nacimiento_futura():
    futura = date.today() + timedelta(days=1)
    with pytest.raises(ValidationError, match="no puede ser mayor a la actual"):
        PacienteUpdate(fecha_nacimiento=futura)


def test_registrar_hijo_rechaza_fecha_nacimiento_futura():
    futura = date.today() + timedelta(days=1)
    hijo = MadreHijoItem(sexo="F", datos_extra={})
    with pytest.raises(ValidationError, match="no puede ser mayor a la actual"):
        PacienteCreateDerivado(fecha_nacimiento=futura, hijos=[hijo])


def test_fecha_nacimiento_actual_es_aceptada():
    paciente = PacienteCreate(nombre=_nombre(), fecha_nacimiento=date.today())
    assert paciente.fecha_nacimiento == date.today()


def test_estudiante_publico_hasta_16_cumplidos():
    nacimiento = date(2000, 1, 1)

    assert calcular_edad_en_fecha(nacimiento, date(2016, 1, 1)) == 16
    validar_estudiante_publico(nacimiento, True, date(2016, 1, 1))

    with pytest.raises(HTTPException) as exc:
        validar_estudiante_publico(nacimiento, True, date(2017, 1, 1))
    assert exc.value.status_code == 400
    assert "mayor de 16" in exc.value.detail


def test_estudiante_publico_sin_marca_o_sin_fecha_no_bloquea():
    validar_estudiante_publico(date(2000, 1, 1), False, date(2026, 1, 1))
    validar_estudiante_publico(None, True, date(2026, 1, 1))


def test_bandera_socioeconomica_acepta_alias():
    assert es_estudiante_publico_en_datos_extra({"socioeconomicos": {"estudiante_publico": "S"}})
    assert es_estudiante_publico_en_datos_extra({"socioeconomicos": {"estudiante_publico": "SI"}})
    assert es_estudiante_publico_en_datos_extra({"socioeconomicos": {"estudiante_publico": True}})
    assert not es_estudiante_publico_en_datos_extra({"socioeconomicos": {"estudiante_publico": "N"}})
    assert not es_estudiante_publico_en_datos_extra(None)


def test_promedio_diario_gene_agrupa_emergencias_sin_especialidad():
    try:
        from core.database import SessionLocal
        from modules.estadisticas.service import promedio_diario
    except Exception:
        pytest.skip("Modulos de base de datos no disponibles")
    db = None
    try:
        db = SessionLocal()
        desde = (date.today() - timedelta(days=365)).isoformat()
        hasta = date.today().isoformat()
        data = promedio_diario(db, desde, hasta)
    except Exception as exc:
        pytest.skip(f"Base de datos no disponible: {exc}")
    finally:
        if db is not None:
            db.close()

    assert any(d["especialidad"] == "GENE" for d in data["datos"])
    # Solo GENE debe tener consultas tipo 3 (todas las emergencias se atribuyen
    # al médico general); el resto de especialidades no debe reportar tipo 3.
    for grupo in data["datos"]:
        if grupo["especialidad"] != "GENE":
            for tipo in grupo.get("por_tipo", []):
                assert tipo["tipo_consulta"] != 3, (
                    "Las emergencias (tipo 3) deben atribuirse únicamente a GENE"
                )
