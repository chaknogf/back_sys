
from types import SimpleNamespace

from modules.sigsa3 import service


class _FakeResult:
    def __init__(self, rows=None, scalar=None):
        self._rows = rows or []
        self._scalar = scalar

    def fetchall(self):
        return self._rows

    def scalar(self):
        return self._scalar


class FakeDB:
    def __init__(self, rows, pacientes=0):
        self.rows = rows
        self.pacientes = pacientes
        self.calls = []

    def execute(self, stmt, params=None):
        sql = str(stmt)
        self.calls.append({"sql": sql, "params": params or {}})
        # La consulta de total_pacientes es un SELECT COUNT(DISTINCT...) sin GROUP BY
        if "COUNT(DISTINCT" in sql and "GROUP BY" not in sql:
            return _FakeResult(scalar=self.pacientes)
        return _FakeResult(rows=self.rows)


def _row(tipo_consulta, norm_code, total, pacientes):
    return SimpleNamespace(_mapping={
        "tipo_consulta": tipo_consulta,
        "norm_code": norm_code,
        "total": total,
        "pacientes": pacientes,
    })


def test_dx_por_codigo_cie_soporta_prefijo_y_filtros(monkeypatch):
    monkeypatch.setattr(service, "_parse_fechas", lambda d, h: (d, h))
    db = FakeDB([_row("1 Primera", "Z392", 3, 2)], pacientes=2)

    res = service.dx_por_codigo_cie(
        db,
        "2026-01-01",
        "2026-01-31",
        ["Z39*"],
        tipo_consulta="1 Primera",
        sexo="f",
    )

    assert res["total_general"] == 3
    assert res["total_pacientes"] == 2
    assert res["datos"][0]["codigo_cie_10"] == "Z392"
    assert res["tipo_consulta"] == "1 Primera"
    assert res["sexo"] == "f"
    call = db.calls[0]
    assert "LIKE :p0" in call["sql"]
    assert call["params"]["p0"] == "Z39%"
    assert "tc.nombre = :tipo_consulta" in call["sql"]
    assert "UPPER(COALESCE(p.sexo, '')) = :sexo" in call["sql"]
    assert call["params"]["sexo"] == "F"


def test_dx_por_codigo_cie_normaliza_codigo_exactos(monkeypatch):
    monkeypatch.setattr(service, "_parse_fechas", lambda d, h: (d, h))
    db = FakeDB([_row("2 Reconsulta", "Z341", 1, 1)], pacientes=1)

    res = service.dx_por_codigo_cie(db, "2026-01-01", "2026-01-31", ["Z:34:1"])

    assert res["datos"][0]["codigo_cie_10"] == "Z341"
    call = db.calls[0]
    assert "= :n0" in call["sql"]
    assert call["params"]["n0"] == "Z341"


def test_dx_z34_aplica_reglas_de_filtro_por_seccion(monkeypatch):
    calls = []

    def fake_dx(db, desde, hasta, codigos, tipo_consulta=None, sexo=None):
        calls.append({
            "codigos": codigos,
            "tipo_consulta": tipo_consulta,
            "sexo": sexo,
        })
        return {
            "desde": desde,
            "hasta": hasta,
            "codigos_filtrados": codigos,
            "datos": [{"tipo_consulta": tipo_consulta or "-", "codigo_cie_10": codigos[0], "total": 1, "pacientes": 1}],
            "total_general": 1,
            "total_pacientes": 1,
        }

    monkeypatch.setattr(service, "dx_por_codigo_cie", fake_dx)
    monkeypatch.setattr(service, "_parse_fechas", lambda d, h: (d, h))

    class FakeDB2:
        def execute(self, stmt, params=None):
            return _FakeResult(scalar=2)

    res = service.dx_z34(FakeDB2(), "2026-01-01", "2026-01-31", tipo_consulta="1 Primera", sexo="M")

    assert calls[0]["codigos"] == ["Z34", "Z341", "Z342", "Z343", "Z344"]
    assert calls[0]["sexo"] is None
    assert calls[0]["tipo_consulta"] == "1 Primera"
    assert calls[1]["codigos"] == ["Z762", "Z39*", "Z014"]
    assert calls[1]["sexo"] == "M"
    assert calls[1]["tipo_consulta"] == "1 Primera"
    assert res["total_general"] == 2
    assert res["total_pacientes"] == 2
    assert res["sexo"] == "M"
    assert res["tipo_consulta"] == "1 Primera"
