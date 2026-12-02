"""Deduplicación de diagnósticos frecuentes SIGSA-3.

`sigsa3_registros` puede contener varias filas para el mismo evento clínico
(mismo `consulta_id` y mismo `codigo_cie_10_id`) por reimportaciones o
reconciliaciones. El reporte debe contar ese evento una sola vez, pero seguir
contando individualmente las filas que aún no tienen `consulta_id`.
"""

import time

import pytest
from sqlalchemy import text

from modules.estadisticas.service import sigsa3_dx_frecuentes


# Fecha aislada: no debería existir data real de SIGSA-3 en este día.
FECHA = "2099-03-15"


@pytest.fixture()
def escenario_dx(db_session):
    """Inserta eventos sintéticos y los elimina al terminar (incluso si falla)."""
    db = db_session
    marca = f"ZZTESTDXDEDUP{int(time.time() * 1000)}"

    # `consulta_id` tiene FK a consultas: se usan dos consultas reales del
    # mismo paciente para aislar el grupo (especialidad, tipo, sexo).
    consultas = db.execute(
        text(
            "SELECT c.id, c.paciente_id, p.sexo FROM consultas c "
            "JOIN pacientes p ON p.id = c.paciente_id "
            "WHERE p.sexo IS NOT NULL AND c.paciente_id IN ("
            "  SELECT paciente_id FROM consultas "
            "  GROUP BY paciente_id HAVING COUNT(*) >= 2"
            ") ORDER BY (p.sexo = 'M') DESC, c.paciente_id, c.id LIMIT 2"
        )
    ).fetchall()
    especialidad = db.execute(
        text("SELECT id FROM especialidades ORDER BY id LIMIT 1")
    ).scalar()
    tipo = db.execute(
        text("SELECT id FROM tipos_consulta_sigsa3 ORDER BY id LIMIT 1")
    ).scalar()
    # Mismos criterios de exclusión del reporte, sin usar LIKE para no chocar
    # con el paramstyle de psycopg2.
    codigos = db.execute(
        text(
            "SELECT id, codigo, descripcion FROM cie10_catalogo "
            "WHERE codigo <> '' AND left(codigo, 1) <> 'Z' "
            "AND left(codigo, 3) NOT IN ('O82', 'O80', 'O62') "
            "ORDER BY id LIMIT 2"
        )
    ).fetchall()

    if (
        len(consultas) < 2
        or especialidad is None
        or tipo is None
        or len(codigos) < 2
    ):
        pytest.skip("Faltan catálogos base para el escenario de deduplicación")

    insertar = text(
        "INSERT INTO sigsa3_registros "
        "(paciente_id, fecha_consulta, tipo_consulta_id, especialidad_id, "
        " codigo_cie_10_id, consulta_id, control, sin_asociar) "
        "VALUES (:pid, :fecha, :tipo, :esp, :dx, :consulta, :control, FALSE)"
    )

    consulta_a, consulta_b = consultas[0].id, consultas[1].id

    def agregar(dx_id, consulta_id, veces):
        for _ in range(veces):
            db.execute(
                insertar,
                {
                    "pid": consultas[0].paciente_id,
                    "fecha": FECHA,
                    "tipo": tipo,
                    "esp": especialidad,
                    "dx": dx_id,
                    "consulta": consulta_id,
                    "control": marca,
                },
            )

    try:
        # 6 filas para el mismo dx: 3 repetidas en una consulta, 1 en otra
        # consulta y 2 sin consulta. Deduplicado debe dar 1 + 1 + 2 = 4.
        agregar(codigos[0].id, consulta_a, 3)
        agregar(codigos[0].id, consulta_b, 1)
        agregar(codigos[0].id, None, 2)
        # Un segundo dx en la misma consulta debe seguir contando aparte.
        agregar(codigos[1].id, consulta_a, 1)
        db.commit()

        yield {
            "paciente": consultas[0],
            "dx1": codigos[0],
            "dx2": codigos[1],
            "marca": marca,
        }
    finally:
        db.rollback()
        db.execute(text("DELETE FROM sigsa3_registros WHERE control = :m"), {"m": marca})
        db.commit()


def _total_por_codigo(datos, codigo):
    for fila in datos:
        if fila["dx"] == codigo or fila["dx"].startswith(f"{codigo} "):
            return fila
    raise AssertionError(f"No se encontró el diagnóstico {codigo} en el reporte")


def test_cuenta_una_vez_el_mismo_dx_en_la_misma_consulta(db_session, escenario_dx):
    reporte = sigsa3_dx_frecuentes(db_session, FECHA, FECHA, top=10)

    # 7 filas fuente, 5 eventos clínicos.
    assert reporte["total_general"] == 5
    assert len(reporte["totales_por_grupo"]) == 1
    assert reporte["totales_por_grupo"][0]["total"] == 5

    dx1 = _total_por_codigo(reporte["datos"], escenario_dx["dx1"].codigo)
    dx2 = _total_por_codigo(reporte["datos"], escenario_dx["dx2"].codigo)

    assert dx1["total"] == 4
    assert dx2["total"] == 1

    # El desglose por sexo sigue sumando el total de cada diagnóstico.
    for fila in (dx1, dx2):
        assert fila["total_m"] + fila["total_f"] == fila["total"]


def test_filas_sin_consulta_se_cuentan_individualmente(db_session, escenario_dx):
    reporte = sigsa3_dx_frecuentes(db_session, FECHA, FECHA, top=10)
    dx1 = _total_por_codigo(reporte["datos"], escenario_dx["dx1"].codigo)

    # 1 (primera consulta) + 1 (segunda consulta) + 2 (sin consulta).
    assert dx1["total"] == 4
