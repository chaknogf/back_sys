"""Agrupación de diagnósticos frecuentes según el filtro de tipo de consulta.

Sin `tipo_consulta` el reporte debe devolver una sola agrupación por
especialidad ("Todos los tipos") con el total del rango. Con
`tipo_consulta` el tipo elegido pasa a ser la agrupación y solo se cuentan
sus registros.
"""

import time

import pytest
from sqlalchemy import text

from modules.estadisticas.service import sigsa3_dx_frecuentes


# Fecha aislada: no debería existir data real de SIGSA-3 en este día.
FECHA = "2099-04-15"


@pytest.fixture()
def escenario_dos_tipos(db_session):
    """Dos filas del mismo dx en tipos distintos; se limpian siempre."""
    db = db_session
    marca = f"ZZTESTDXAGRUP{int(time.time() * 1000)}"

    especialidad = db.execute(
        text("SELECT id FROM especialidades ORDER BY id LIMIT 1")
    ).scalar()
    tipos = db.execute(
        text("SELECT id, nombre FROM tipos_consulta_sigsa3 ORDER BY id LIMIT 2")
    ).fetchall()
    codigo = db.execute(
        text(
            "SELECT id, codigo FROM cie10_catalogo "
            "WHERE codigo <> '' AND left(codigo, 1) <> 'Z' "
            "AND left(codigo, 3) NOT IN ('O82', 'O80', 'O62') "
            "ORDER BY id LIMIT 1"
        )
    ).first()
    paciente = db.execute(
        text("SELECT id FROM pacientes WHERE sexo IS NOT NULL ORDER BY id LIMIT 1")
    ).scalar()

    if especialidad is None or len(tipos) < 2 or codigo is None or paciente is None:
        pytest.skip("Faltan catálogos base para el escenario de agrupación")

    insertar = text(
        "INSERT INTO sigsa3_registros "
        "(paciente_id, fecha_consulta, tipo_consulta_id, especialidad_id, "
        " codigo_cie_10_id, control, sin_asociar) "
        "VALUES (:paciente, :fecha, :tipo, :esp, :dx, :control, FALSE)"
    )

    try:
        for tipo in tipos:
            db.execute(
                insertar,
                {
                    "paciente": paciente,
                    "fecha": FECHA,
                    "tipo": tipo.id,
                    "esp": especialidad,
                    "dx": codigo.id,
                    "control": marca,
                },
            )
        db.commit()

        yield {
            "especialidad_id": especialidad,
            "tipo_a": tipos[0],
            "tipo_b": tipos[1],
            "codigo": codigo.codigo,
            "marca": marca,
        }
    finally:
        db.rollback()
        db.execute(text("DELETE FROM sigsa3_registros WHERE control = :m"), {"m": marca})
        db.commit()


def _grupo(reporte):
    assert len(reporte["totales_por_grupo"]) == 1, reporte["totales_por_grupo"]
    return reporte["totales_por_grupo"][0]


def test_sin_tipo_agrupa_el_total_de_la_especialidad(db_session, escenario_dos_tipos):
    reporte = sigsa3_dx_frecuentes(db_session, FECHA, FECHA, top=10)

    grupo = _grupo(reporte)
    assert grupo["tipo_consulta"] == "Todos los tipos"
    assert grupo["total"] == 2
    assert reporte["total_general"] == 2


def test_con_tipo_filtra_y_agrupa_ese_tipo(db_session, escenario_dos_tipos):
    tipo = escenario_dos_tipos["tipo_a"]

    reporte = sigsa3_dx_frecuentes(db_session, FECHA, FECHA, top=10, tipo_consulta=tipo.id)

    grupo = _grupo(reporte)
    assert grupo["tipo_consulta"] == tipo.nombre
    assert grupo["total"] == 1
    assert reporte["total_general"] == 1
