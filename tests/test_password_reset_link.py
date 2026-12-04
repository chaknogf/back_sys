"""Pruebas del enlace de recuperación de contraseña.

El enlace enviado por correo debe apuntar siempre a la URL pública de
producción (htecpan.com), nunca a localhost aunque el entorno de desarrollo
tenga ``FRONTEND_URL=http://localhost:4200``.
"""

import sys
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient

from core.config import (
    APP_BASE_URL,
    PRODUCTION_APP_BASE_URL,
    is_local_url,
    resolve_app_base_url,
)
from core.database import get_db
from main import app

# ``modules.users.router`` es un paquete que reexporta el objeto APIRouter, así
# que buscamos el módulo real para poder parchear la tarea de correo.
users_router_module = sys.modules["modules.users.router"]


class _FakeQuery:
    def __init__(self, user):
        self._user = user

    def filter(self, *args, **kwargs):
        return self

    def first(self):
        return self._user


class _FakeDB:
    def __init__(self, user):
        self._user = user

    def query(self, *args, **kwargs):
        return _FakeQuery(self._user)


@pytest.mark.parametrize(
    ("explicit", "frontend", "environment"),
    [
        (None, "http://localhost:4200", "development"),
        (None, "http://127.0.0.1:4200", "development"),
        (None, "http://localhost:4200/", "production"),
        ("http://localhost:4200", "http://localhost:4200", "production"),
    ],
)
def test_resolver_ignora_localhost(explicit, frontend, environment):
    assert (
        resolve_app_base_url(
            explicit_app_base_url=explicit,
            frontend_url=frontend,
            environment=environment,
        )
        == PRODUCTION_APP_BASE_URL
    )


def test_resolver_respeta_url_publica_explicita():
    assert (
        resolve_app_base_url(
            explicit_app_base_url="https://www.htecpan.com/medicapp/",
            frontend_url="http://localhost:4200",
            environment="production",
        )
        == "https://www.htecpan.com/medicapp"
    )


def test_resolver_respeta_url_publica_de_frontend():
    assert (
        resolve_app_base_url(
            explicit_app_base_url=None,
            frontend_url="https://www.htecpan.com/medicapp/",
            environment="development",
        )
        == "https://www.htecpan.com/medicapp"
    )


def test_resolver_sin_configuracion_usa_produccion():
    assert (
        resolve_app_base_url(
            explicit_app_base_url=None,
            frontend_url=None,
            environment="development",
        )
        == PRODUCTION_APP_BASE_URL
    )


@pytest.mark.parametrize(
    "value",
    [
        "https://htecpan.com",
        "https://htecpan.com/",
        "https://www.htecpan.com",
        "https://www.htecpan.com/",
        "https://www.htecpan.com/medicapp/",
    ],
)
@pytest.mark.parametrize("campo", ["explicit_app_base_url", "frontend_url"])
def test_resolver_agrega_subpath_de_la_app(value, campo):
    """Una URL del dominio público sin `/medicapp` rompía los enlaces."""
    kwargs = {"explicit_app_base_url": None, "frontend_url": None}
    kwargs[campo] = value
    assert resolve_app_base_url(**kwargs) == PRODUCTION_APP_BASE_URL


def test_enlace_de_bienvenida_usa_la_ruta_de_reset():
    """El alta de usuario debe enviar un enlace directo a definir contraseña."""
    from modules.users.service import build_password_reset_link

    link = build_password_reset_link("nuevo@example.com", expires_minutes=1440)
    assert link.startswith(f"{PRODUCTION_APP_BASE_URL}/resetpass?")
    assert "htecpan.com/" in link
    params = parse_qs(urlparse(link).query)
    assert params["email"] == ["nuevo@example.com"]
    assert params["token"]


def test_url_publica_actual_no_es_localhost():
    assert APP_BASE_URL == PRODUCTION_APP_BASE_URL
    assert not is_local_url(APP_BASE_URL)


def test_endpoint_genera_enlace_de_produccion(monkeypatch):
    """El correo de recuperación debe llevar el dominio público y los datos."""
    captured = {}

    def fake_send_reset_password_email(email, nombre, link):
        captured.update(email=email, nombre=nombre, link=link)

    monkeypatch.setattr(
        users_router_module,
        "send_reset_password_email",
        fake_send_reset_password_email,
    )

    user = SimpleNamespace(email="paciente@example.com", nombre="Paciente")
    app.dependency_overrides[get_db] = lambda: _FakeDB(user)
    try:
        response = TestClient(app).post(
            "/users/recuperar/solicitar",
            json={"email": "paciente@example.com"},
        )
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 200
    assert captured["email"] == "paciente@example.com"

    link = captured["link"]
    assert link.startswith(f"{PRODUCTION_APP_BASE_URL}/resetpass?")
    assert "htecpan.com" in link
    assert not is_local_url(link)

    params = parse_qs(urlparse(link).query)
    assert params["email"] == ["paciente@example.com"]
    assert params["token"]
