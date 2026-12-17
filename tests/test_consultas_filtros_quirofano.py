"""Filtros usados por el panel de quirófano sobre ``GET /consultas/``.

Los datos son los de la base de pruebas compartida: se toma una consulta real
como referencia para no depender de fixtures con IDs fijos.
"""

import pytest


CONSULTA_SIN_FILTRAR = {"limit": 50, "activo": True}


def _consultas(client, auth_headers, **filtros):
    r = client.get("/consultas/", params={**CONSULTA_SIN_FILTRAR, **filtros}, headers=auth_headers)
    assert r.status_code == 200, r.text
    return r.json()


def _primera_con_campo(client, auth_headers, campo):
    for c in _consultas(client, auth_headers)["consultas"]:
        if c.get(campo):
            return c[campo]
    pytest.skip(f"no hay consultas de prueba con {campo}")


def test_expediente_acepta_coincidencia_parcial(client, auth_headers):
    sufijo = _primera_con_campo(client, auth_headers, "expediente")[-4:]

    assert _consultas(client, auth_headers, expediente=sufijo)["total"] >= 1
    assert _consultas(client, auth_headers, expediente="NO-EXISTE-9999")["total"] == 0


def test_documento_acepta_coincidencia_parcial(client, auth_headers):
    sufijo = _primera_con_campo(client, auth_headers, "documento")[-4:]

    assert _consultas(client, auth_headers, documento=sufijo)["total"] >= 1
    assert _consultas(client, auth_headers, documento="NO-EXISTE-9999")["total"] == 0


def test_q_busca_por_nombre(client, auth_headers):
    consultas = _consultas(client, auth_headers)["consultas"]
    nombre = next(
        (c["paciente"]["nombre"]["primer_nombre"] for c in consultas
         if (c.get("paciente") or {}).get("nombre", {}).get("primer_nombre")),
        None,
    )
    if not nombre:
        pytest.skip("no hay consultas de prueba con nombre de paciente")

    sin_coincidencias = "ZZZ-NO-EXISTE-9999"
    assert _consultas(client, auth_headers, q=nombre)["total"] >= 1
    assert _consultas(client, auth_headers, q=sin_coincidencias)["total"] == 0


def test_rango_de_fechas_filtra_ambos_extremos(client, auth_headers):
    fecha = _primera_con_campo(client, auth_headers, "fecha_consulta")
    if isinstance(fecha, str):
        fecha = fecha[:10]
    else:
        fecha = fecha.isoformat()[:10]

    resultado = _consultas(client, auth_headers, fecha_desde=fecha, fecha_hasta=fecha)
    assert resultado["total"] >= 1
    assert all((c.get("fecha_consulta") or "")[:10] == fecha for c in resultado["consultas"])

    vacio = _consultas(client, auth_headers, fecha_desde="2999-01-01", fecha_hasta="2999-01-31")
    assert vacio["total"] == 0
