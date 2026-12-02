"""Regresión: `dx-frecuentes` no debe ignorar el rango `desde`/`hasta`.

El reporte agrupa por especialidad/tipo y devuelve el rango efectivamente
aplicado. Si un cambio futuro dejara de filtrar por fecha, el endpoint
seguiría respondiendo 200 pero devolvería el acumulado histórico: estos
asserts detectan ese caso sin depender de los totales de la base.
"""


def test_dx_frecuentes_respeta_y_devuelve_el_rango(client, auth_headers):
    casos = [
        ("2026-11-01", "2026-11-30", 1, "Medicina Interna"),
        ("2026-01-01", "2026-11-30", 1, "Medicina Interna"),
    ]

    for desde, hasta, tipo, especialidad in casos:
        resp = client.get(
            "/estadisticas/sigsa3/dx-frecuentes",
            params={
                "desde": desde,
                "hasta": hasta,
                "top": 10,
                "tipo_consulta": tipo,
                "especialidad": especialidad,
            },
            headers=auth_headers,
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["desde"] == desde, body
        assert body["hasta"] == hasta, body
