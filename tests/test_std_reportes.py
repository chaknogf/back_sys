"""CRUD y filtros de las tablas STD (`/std-reportes/{recurso}`).

Las once tablas comparten el contrato `{total, registros}`; estos tests
verifican el catálogo, los listados, los filtros y un ciclo CRUD completo
contra la base real, limpiando siempre los registros creados.
"""

import time

import pytest

RECURSOS = {
    "aliemntacion",
    "anestesias",
    "enfermeria",
    "estudios",
    "farmacia",
    "laboratorio",
    "metas-fisicas",
    "productos-afines",
    "rayosx",
    "servicios-generales",
    "trabajo-social",
}


def _marca(prefijo: str) -> str:
    return f"{prefijo}-{int(time.time() * 1000)}"


def _crear(client, headers, recurso, payload):
    resp = client.post(f"/std-reportes/{recurso}", json=payload, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


def _eliminar(client, headers, recurso, registro_id):
    resp = client.delete(f"/std-reportes/{recurso}/{registro_id}", headers=headers)
    assert resp.status_code == 204, resp.text


def test_catalogo_lista_las_once_tablas(client, auth_headers):
    resp = client.get("/std-reportes", headers=auth_headers)

    assert resp.status_code == 200, resp.text
    recursos = {item["recurso"] for item in resp.json()}
    assert recursos == RECURSOS
    for item in resp.json():
        assert item["tabla"].startswith("std_")
        assert item["columnas"]
        assert {"skip", "limit", "q"} <= set(item["filtros"])
        assert isinstance(item["total_registros"], int)


def test_listados_devuelven_contrato_total_registros(client, auth_headers):
    for recurso in RECURSOS:
        resp = client.get(
            f"/std-reportes/{recurso}?skip=0&limit=5", headers=auth_headers
        )
        assert resp.status_code == 200, f"{recurso}: {resp.text}"
        body = resp.json()
        assert isinstance(body["total"], int), recurso
        assert isinstance(body["registros"], list), recurso
        assert len(body["registros"]) <= 5, recurso


def test_crud_y_filtros_de_trabajo_social(client, auth_headers):
    marca = _marca("ZZTESTSTD")
    creados = []
    try:
        enero = _crear(
            client,
            auth_headers,
            "trabajo-social",
            {"anio": 2099, "mes": 1, "variables": {"referencia": marca, "total": 3}},
        )
        febrero = _crear(
            client,
            auth_headers,
            "trabajo-social",
            {"anio": 2099, "mes": 2, "variables": {"referencia": marca, "total": 5}},
        )
        creados = [enero["id"], febrero["id"]]

        resp = client.get(
            "/std-reportes/trabajo-social?anio=2099&mes=1", headers=auth_headers
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["total"] >= 1
        assert all(r["mes"] == 1 for r in body["registros"])

        # `q` busca también dentro de las columnas JSONB.
        resp = client.get(
            f"/std-reportes/trabajo-social?q={marca}", headers=auth_headers
        )
        assert resp.status_code == 200, resp.text
        ids = {r["id"] for r in resp.json()["registros"]}
        assert {enero["id"], febrero["id"]} <= ids

        resp = client.get(
            f"/std-reportes/trabajo-social/{enero['id']}", headers=auth_headers
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["variables"]["total"] == 3

        resp = client.put(
            f"/std-reportes/trabajo-social/{enero['id']}",
            json={"anio": 2099, "mes": 1, "variables": {"referencia": marca, "total": 9}},
            headers=auth_headers,
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["variables"]["total"] == 9

        _eliminar(client, auth_headers, "trabajo-social", enero["id"])
        creados.remove(enero["id"])
        resp = client.get(
            f"/std-reportes/trabajo-social/{enero['id']}", headers=auth_headers
        )
        assert resp.status_code == 404, resp.text
    finally:
        for registro_id in creados:
            client.delete(
                f"/std-reportes/trabajo-social/{registro_id}", headers=auth_headers
            )


def test_filtro_tipo_en_anestesias(client, auth_headers):
    marca = _marca("ZZTESTANEST")
    creado = None
    try:
        creado = _crear(
            client,
            auth_headers,
            "anestesias",
            {
                "anio": 2099,
                "mes": 3,
                "tipo_anestesia": marca,
                "masculino": "2",
                "femenino": "1",
                "otros_datos": {"nota": marca},
            },
        )

        resp = client.get(
            f"/std-reportes/anestesias?tipo={marca}", headers=auth_headers
        )
        assert resp.status_code == 200, resp.text
        assert all(r["tipo_anestesia"] == marca for r in resp.json()["registros"])
        assert creado["id"] in {r["id"] for r in resp.json()["registros"]}
    finally:
        if creado:
            _eliminar(client, auth_headers, "anestesias", creado["id"])


def test_filtro_q_no_falla_en_metas_fisicas(client, auth_headers):
    # `ue` es numérico: la búsqueda `q` no debe intentar aplicarle ilike.
    resp = client.get(
        "/std-reportes/metas-fisicas?q=ZZTEST", headers=auth_headers
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["total"] == 0


def test_estadisticas_agregan_columnas_y_jsonb(client, auth_headers):
    marca = _marca("ZZTESTSTATS")
    creados = []
    try:
        creados.append(
            _crear(
                client,
                auth_headers,
                "anestesias",
                {
                    "anio": 2099,
                    "mes": 4,
                    "tipo_anestesia": marca,
                    "masculino": "2",
                    "femenino": "3",
                    "otros_datos": {
                        "dosis": 5,
                        "extra": {"dosis": 1.5},
                        "nota": "texto no sumable",
                    },
                },
            )["id"]
        )
        creados.append(
            _crear(
                client,
                auth_headers,
                "anestesias",
                {
                    "anio": 2099,
                    "mes": 5,
                    "tipo_anestesia": marca,
                    "masculino": "1",
                    "femenino": "1",
                    "otros_datos": {"dosis": 2},
                },
            )["id"]
        )

        resp = client.get(
            f"/std-reportes/anestesias/estadisticas?anio=2099&tipo={marca}",
            headers=auth_headers,
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["total_registros"] == 2
        assert body["recurso"] == "anestesias"
        assert body["tabla"] == "std_anestesias"

        totales = {c["ruta"]: c["total"] for c in body["conceptos"]}
        assert totales["masculino"] == 3
        assert totales["femenino"] == 4
        assert totales["otros_datos.dosis"] == 7
        assert totales["otros_datos.extra.dosis"] == 1.5
        assert "otros_datos.nota" not in totales

        assert [p["mes"] for p in body["por_periodo"]] == [4, 5]
        assert all(p["registros"] == 1 for p in body["por_periodo"])
        assert body["por_tipo"] == [{"valor": marca, "registros": 2}]
    finally:
        for registro_id in creados:
            client.delete(
                f"/std-reportes/anestesias/{registro_id}", headers=auth_headers
            )


def test_estadisticas_sin_periodo_no_falla(client, auth_headers):
    resp = client.get("/std-reportes/enfermeria/estadisticas", headers=auth_headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["recurso"] == "enfermeria"
    assert body["total_registros"] >= 0
    assert isinstance(body["conceptos"], list)


def test_recurso_desconocido_404(client, auth_headers):
    resp = client.get("/std-reportes/nope", headers=auth_headers)
    assert resp.status_code == 404, resp.text


def test_endpoints_exigen_autenticacion(client):
    assert client.get("/std-reportes").status_code == 401
    assert client.get("/std-reportes/trabajo-social").status_code == 401
    assert (
        client.post("/std-reportes/trabajo-social", json={}).status_code == 401
    )
