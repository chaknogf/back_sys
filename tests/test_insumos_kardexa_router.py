"""Aísla el contrato HTTP de Kardexa sin romper el contrato histórico /insumos.

Estas pruebas NO requieren BD: solo inspeccionan el esquema OpenAPI para
verificar que ambos prefijos existen y exponen las mismas operaciones.
Esto permite que Kardexa evolucione con rutas propias mientras /insumos
sigue estable para otros clientes.
"""

from main import app


def _paths_by_prefix(spec: dict, prefix: str) -> dict[tuple[str, str], dict]:
    out = {}
    for path, methods in spec["paths"].items():
        if path == prefix or path.startswith(prefix + "/"):
            for method, op in methods.items():
                if method.lower() not in {"get", "post", "put", "patch", "delete"}:
                    continue
                out[(method.lower(), path)] = op
    return out


def test_kardexa_insumos_exposes_same_contract_as_legacy_insumos():
    spec = app.openapi()
    legacy = _paths_by_prefix(spec, "/insumos")
    kardexa = _paths_by_prefix(spec, "/kardexa/insumos")

    assert legacy, "no se encontraron rutas /insumos en OpenAPI"
    assert kardexa, "no se encontraron rutas /kardexa/insumos en OpenAPI"

    legacy_keys = {(m, p.removeprefix("/insumos")) for m, p in legacy}
    kardexa_keys = {(m, p.removeprefix("/kardexa/insumos")) for m, p in kardexa}

    assert kardexa_keys == legacy_keys


def test_kardexa_insumos_keeps_legacy_paths_intact():
    spec = app.openapi()
    paths = spec["paths"]

    # Contrato histórico sigue presente.
    assert "/insumos/" in paths
    assert "/insumos/almacenes" in paths
    assert "/insumos/lotes" in paths
    assert "/insumos/requisiciones" in paths
    assert "/insumos/despachos" in paths
    assert "/insumos/atenciones" in paths
    assert "/insumos/unidosis" in paths

    # Contrato aislado Kardexa presente en paralelo.
    assert "/kardexa/insumos/" in paths
    assert "/kardexa/insumos/almacenes" in paths
    assert "/kardexa/insumos/lotes" in paths
    assert "/kardexa/insumos/requisiciones" in paths
    assert "/kardexa/insumos/despachos" in paths
    assert "/kardexa/insumos/atenciones" in paths
    assert "/kardexa/insumos/unidosis" in paths


def test_kardexa_routes_share_operation_shape_with_legacy():
    """Misma operación (método+path relativo) debe conservar params y body."""
    spec = app.openapi()
    legacy = _paths_by_prefix(spec, "/insumos")
    kardexa = _paths_by_prefix(spec, "/kardexa/insumos")

    for method, legacy_path in legacy:
        rel = legacy_path.removeprefix("/insumos")
        k_op = kardexa[(method, f"/kardexa/insumos{rel}")]
        l_op = legacy[(method, legacy_path)]

        l_params = [(p.get("name"), p.get("in"), p.get("required")) for p in l_op.get("parameters", [])]
        k_params = [(p.get("name"), p.get("in"), p.get("required")) for p in k_op.get("parameters", [])]
        assert k_params == l_params, (method, rel)

        assert ("requestBody" in k_op) == ("requestBody" in l_op), (method, rel)
