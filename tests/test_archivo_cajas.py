"""Tests de integración del archivo de cajas.

Cubre: creación con código automático, detalle público por token, edición de
texto sin cambiar códigos, rechazo de cambios de código y listado autenticado.
"""

import re
import uuid

import pytest

from core.database import SessionLocal
from modules.archivo_cajas.models import ArchivoCajaModel

_creados: list[int] = []


def _suf() -> str:
    return uuid.uuid4().hex[:8].upper()


def _crear(client, auth_headers, suf: str):
    r = client.post(
        "/archivo-cajas/",
        headers=auth_headers,
        json={
            "titulo": f"Caja {suf}",
            "contenido": f"Contenido inicial {suf}",
        },
    )
    assert r.status_code == 201, r.text
    data = r.json()
    _creados.append(data["id"])
    return data


@pytest.fixture(scope="module", autouse=True)
def _limpieza(db_session):
    yield
    db = SessionLocal()
    try:
        if _creados:
            (
                db.query(ArchivoCajaModel)
                .filter(ArchivoCajaModel.id.in_(_creados))
                .delete(synchronize_session=False)
            )
            db.commit()
    finally:
        db.close()


def test_crear_y_detalle_publico(client, auth_headers):
    suf = _suf()
    caja = _crear(client, auth_headers, suf)

    assert re.fullmatch(r"CAJA-\d{4}-\d{6}", caja["codigo"])
    assert len(caja["token_publico"]) >= 20
    assert caja["activo"] is True

    publico = client.get(f"/archivo-cajas/publico/{caja['token_publico']}")
    assert publico.status_code == 200
    body = publico.json()
    assert body["codigo"] == caja["codigo"]
    assert body["contenido"] == f"Contenido inicial {suf}"
    assert "token_publico" not in body


def test_vista_publica_muestra_contenido_actual(client, auth_headers):
    suf = _suf()
    caja = _crear(client, auth_headers, suf)

    vista = client.get(f"/archivo-cajas/publico/{caja['token_publico']}/ver")
    assert vista.status_code == 200
    assert vista.headers["content-type"].startswith("text/html")
    assert f"Caja {suf}" in vista.text
    assert f"Contenido inicial {suf}" in vista.text
    assert caja["codigo"] in vista.text


def test_editar_contenido_no_cambia_codigos(client, auth_headers):
    suf = _suf()
    caja = _crear(client, auth_headers, suf)
    nuevo_contenido = f"Contenido editado {suf}"

    r = client.put(
        f"/archivo-cajas/{caja['id']}",
        headers=auth_headers,
        json={"titulo": f"Caja editada {suf}", "contenido": nuevo_contenido},
    )
    assert r.status_code == 200, r.text
    actualizado = r.json()
    assert actualizado["codigo"] == caja["codigo"]
    assert actualizado["token_publico"] == caja["token_publico"]
    assert actualizado["contenido"] == nuevo_contenido

    publico = client.get(f"/archivo-cajas/publico/{caja['token_publico']}")
    assert publico.status_code == 200
    assert publico.json()["contenido"] == nuevo_contenido


def test_no_acepta_cambio_de_codigo(client, auth_headers):
    suf = _suf()
    caja = _crear(client, auth_headers, suf)

    r = client.put(
        f"/archivo-cajas/{caja['id']}",
        headers=auth_headers,
        json={"codigo": "CAJA-FAKE-000001"},
    )
    assert r.status_code == 422


def test_crear_requiere_autenticacion(client):
    r = client.post(
        "/archivo-cajas/",
        json={"titulo": "Sin token", "contenido": "No debe guardarse"},
    )
    assert r.status_code == 401


def test_listado_autenticado(client, auth_headers):
    suf = _suf()
    caja = _crear(client, auth_headers, suf)

    r = client.get("/archivo-cajas/?skip=0&limit=200", headers=auth_headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert isinstance(body["total"], int) and body["total"] >= 1
    ids = {item["id"] for item in body["items"]}
    assert caja["id"] in ids


def test_publico_inexistente_devuelve_404(client):
    r = client.get("/archivo-cajas/publico/no-existe")
    assert r.status_code == 404
