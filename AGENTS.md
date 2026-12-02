# AGENTS.md - back_sys (Backend)

## Quick Start

```bash
# Development
uvicorn main:app --reload          # http://localhost:8000
# Docs at http://localhost:8000/docs (Swagger) or /redoc

# Tests
pytest tests/ -v

# Deploy
./deploy.sh
```

## Stack

- **Framework**: FastAPI 0.139 (Python 3.11+; dev corriendo 3.14)
- **Server**: Uvicorn 0.38 (workers via gunicorn 26)
- **Database**: PostgreSQL 18 (db: `hospital`)
- **ORM**: SQLAlchemy 2.0 + psycopg2-binary
- **Auth**: JWT (joserfc HS256) + Argon2 (passlib)
- **Validation**: Pydantic 2.12
- **Email**: FastAPI-Mail (SMTP Gmail) + Jinja2 templates
- **Cache / Rate limit**: Redis 8 (fastapi-cache2 + slowapi; fallback a memoria)
- **Testing**: pytest 9 + FastAPI TestClient
- **Package manager**: Poetry (primario) + pip (`requirements.txt` es el que usa `deploy.sh`)

## Roles & Authorization

- **Roles actuales**: `admin`, `regular` (campo `users.role`, `String(20)`, sin enum ni CHECK). Todo usuario nuevo se crea como `regular` (`modules/users/service.py`).
- **Guards**: `get_current_user` (cualquier autenticado) y `get_current_admin_user` (solo `admin`, `core/security.py`).
- **No existe rol read-only**: para un CRM con solo-GET habría que introducir un rol `read_only` + una dependency `require_role(*roles)` (ver auditoría).
- **⚠️ Riesgos conocidos** (pendientes de corregir):
  - `PUT /users/{id}` permite que un usuario se auto-asigne `role: admin` (`modules/users/router.py:65`, `schemas.py:25`).
  - `POST /pacientes/merge`, borrados individuales de SIGSA-3/consultas/constancias/procedimientos y `GET /audit-log` solo exigen `auth`, no admin.
  - `GET /users/{id}` expone email/rol/unidad de cualquier usuario a cualquier autenticado.

## Architecture: Modular Monolith

```
back_sys/
├── main.py                    # FastAPI app entry point
├── core/                      # Shared framework
│   ├── config.py              # Env vars (JWT, mail, DB)
│   ├── database.py            # SQLAlchemy engine + session
│   ├── security.py            # JWT creation/verify, Argon2 hash
│   ├── dependencies.py        # FastAPI DI re-exports
│   ├── exceptions.py          # Global error handlers (422, 409, 500)
│   └── mail.py                # FastAPI-Mail config
├── modules/                   # 36 domain packages (34 routers, 2 models-only)
│   ├── auth/                  # POST /auth/login, GET /auth/me
│   ├── users/                 # Full user CRUD
│   ├── pacientes/             # Patient CRUD, duplicates (trigram/soundex), merge, neonates
│   ├── consultas/             # Medical consultations registry
│   ├── ciclos/                # Clinical cycles
│   ├── encamamiento/          # Bed census by service
│   ├── eventos/               # Clinical events (admission, evolution, discharge)
│   ├── personal_atencion/     # Doctors/staff CRUD (tabla personal_atencion)
│   ├── citas/                 # Appointments
│   ├── expediente/            # Correlative number generation
│   ├── constancias_nacimiento/ # Birth certificates
│   ├── prestamos/             # Record/file loans
│   ├── procedimientos/        # Procedure catalog + records
│   ├── municipios/            # Guatemalan municipalities
│   ├── nacimientos/           # Birth records from madre-hijo
│   ├── paises_iso/            # ISO country codes
│   ├── renap/                 # RENAP civil registry integration
│   ├── totales/               # Real-time dashboard KPIs
│   ├── estadisticas/          # Statistics & reports
│   ├── audit_log/             # Access audit logging
│   ├── laboratorios/          # Lab tests (models only)
│   ├── rayos_x/               # X-rays (models only)
│   ├── sigsa3/                # SIGSA-3 consultation registry
│   ├── cie10/                 # CIE-10 catalog search + LLM
│   ├── censo_camas/           # Bed census registry
│   ├── defunciones/           # Death records
│   ├── nacimientos_legacy/    # Legacy birth data
│   ├── chat/                  # NL→SQL read-only chat assistant
│   └── common/schemas.py      # Shared Pydantic schemas
└── tests/                     # pytest tests
```

## Module Convention

Each module in `modules/` contains:
- `router.py` → Route definitions
- `schemas.py` → Pydantic models
- `models.py` → SQLAlchemy ORM models
- `service.py` → Business logic

## API Overview

All routes under root path `/fah` (e.g., `https://host/fah/auth/login`).

| Module | Prefix | Key Endpoints |
|--------|--------|---------------|
| Health | `/health` | `GET /health` (DB check) |
| Auth | `/auth` | `POST /login`, `GET /me` |
| Users | `/users` | `GET/POST`, `GET/PUT /{id}`, `DELETE /{id}` |
| Patients | `/pacientes` | `GET/POST`, `GET/PATCH /{id}`, `/duplicados`, `/merge`, `/madre-hijo/{id}` (auto-crea constancia_nacimiento + nacimiento), `/neonatales` |
| Consultations | `/consultas` | `GET/POST`, `GET/PATCH /{id}`, `/registro`, `/pacienteId/{id}` |
| Doctors | `/personal-atencion` | `GET/POST`, `GET/PUT/DELETE /{id}` |
| Encamamiento | `/encamamiento` | `GET/POST`, `GET/PATCH/DELETE /{id}`, filtros: `activo` |
| Appointments | `/citas` | `GET/POST`, `GET/PUT/DELETE /{id}`, `/disponibles` |
| Cycles | `/ciclos` | `GET/POST`, `GET /{id}` |
| Events | `/eventos` | `GET/POST`, `PATCH/DELETE /{id}` |
| Procedures | `/procedimientos` | realizaciones/reportes; catálogo canónico en `/catalogo-procedimientos/` |
| Correlatives | `/correlativos` | `POST /expediente`, `/emergencia`, `/constancia_nacimiento`, `/constancia_defuncion`, `/constancia_medica` |
| Birth Certs | `/constancias-nacimiento` | `GET/POST`, `GET /{id}`, `/historial/{id}`, `PATCH /{id}/estado-informe` |
| Deaths | `/defunciones` | `POST/GET`, `GET/PATCH/DELETE /{id}`, `/registrar/{paciente_id}`, `/sincronizar`, `/pacientes` |
| Censo Camas | `/censo-camas` | One row per date/service with nested male/female movement counts; `GET/POST`, `PUT/DELETE /{id}`, `/upsert`, `/bulk`, `/importar-csv`, `/importar-csv-transversal`, `/eliminar-por-periodo`, `/resumen/{fecha}`, `/estadisticas` |
| CIE-10 | `/cie10` | `GET /catalogo`, `GET /buscar`, `POST /sugerir` |
| Loans | `/prestamos` | `GET/POST`, `GET/PUT/DELETE /{id}` |
| Municipalities | `/municipios` | `GET /` (filtros: `q`, `codigo`, `municipio`, `departamento`, `vecindad`), `GET /departamentos` |
| Births | `/nacimientos` | `GET/POST`, `GET/PATCH/DELETE /{id}`, `/desde-paciente/{id}`, `/sincronizar` (unifica madre-hijo + legacy), `/referenciar-legacy` (cruza con `nacimientos_legacy`). **Sin datos redundantes:** expediente, sexo, fecha_nac, neonatales se obtienen vía JOIN con `pacientes`. Columnas computadas: `peso_gramos`, `clasificacion_nacimiento` (EBP/MBP/BP/PN), `trabajo_parto` (Prematuro/a Termino/Prolongado) |
| Countries | `/paises` | `GET /`, `GET /select` |
| RENAP | `/renap` | `GET /persona` |
| Statistics | `/estadisticas` | `/consultas/pacientesAtendidos`, `/consultas/hospitalizacion-infantil`, `/consultas/promedioDiario`, `/consultas/personal-hospital`, `/consultas/estudiante-publico`, `/consultas/reingresos`, `/consultas/reingresos-tipo3`, `/consultas/mayores-a-7-dias`, `/consultas/indicadores`, `/consultas/referencias`, `/nacimientos`, `/sigsa3/por-especialidad`, `/sigsa3/dx-frecuentes` |
| SIGSA-3 | `/sigsa3` | `GET/POST`, `GET/PUT/DELETE /{id}`, `POST /importar-excel`, `POST /eliminar-por-ids`, `POST /eliminar-por-periodo`, `POST /asociar-medico`, `POST /asociar-todo`, filtros: personal_salud, fecha, nombre, sexo, tipo_consulta, especialidad, cie10, q |
| Totales | `/totales` | `GET /` (KPIs dashboard, 7 indicadores, opcional `fecha`) |
| Audit | `/audit-log` | `GET /` |

## Database

- **Name**: `hospital` (PostgreSQL)
- **Extensions**: `pg_trgm`, `unaccent`
- **Key tables**: `pacientes` (JSONB fields), `consultas`, `personal_atencion`, `users`, `citas`, `ciclos_consulta`, `eventos_consulta`, `procedimientos`, `proce_medicos`, `constancia_nacimiento`, `prestamos`, `expediente_control`, `municipios`, `paises_iso`, `audit_log`, `laboratorios`, `rayos_x`, `encamamiento`, `nacimientos` (sin datos redundantes — solo `id`, `paciente_id`, `madre_id`, `registrador_id`, `peso_gramos`, `clasificacion_nacimiento`, `trabajo_parto`, timestamps), `nacimientos_legacy`, `sigsa3`, `censo_camas`, `defunciones`, `cie10_catalogo`, `personal_salud`
- **Indexes**: GIN on JSONB, partial unique indexes, trigram GIN on `nombre_completo`
- **Trigger**: `trg_set_nombre_completo` auto-generates full name from JSONB `nombre` before insert/update
- **Tables with `personal_salud`**: Catalog of healthcare workers for SIGSA-3 association, linked to `personal_atencion` table

## Full Endpoint Reference

All routes under root path `/fah`. Auth: `admin` = requires `get_current_admin_user`; `auth` = requires `get_current_user`; `public` = no auth.

| Module | Method | Path | Auth | Response | Description |
|--------|--------|------|------|----------|-------------|
| Health | GET | `/health` | public | `{"status","database"}` | Health check |
| Auth | POST | `/auth/login` | public | `TokenResponse` | Login |
| Auth | GET | `/auth/me` | auth | dict | Current user |
| Users | GET | `/users/` | admin | `UsersList` | List (filtros: username, id, email, rol) |
| Users | GET | `/users/{user_id}` | auth | `UserResponse` | By ID |
| Users | POST | `/users/` | admin | `UserCreate` | Create (envía email) |
| Users | PUT | `/users/{user_id}` | admin/self | `UserResponse` | Update |
| Users | PATCH | `/users/recuperar` | public | dict | Reset password |
| Users | DELETE | `/users/{user_id}` | admin | 204 | Soft delete |
| Pacientes | GET | `/pacientes/buscar` | auth | `PacienteListResponse` | Búsqueda paginada compartida con recepción; incluye documento de consulta |
| Pacientes | GET | `/pacientes/neonatales` | auth | `PacienteListResponse` | Neonatales |
| Pacientes | GET | `/pacientes/personal-hospital` | auth | `PacienteListResponse` | Personal hospital (`datos_extra.socioeconomicos.personal_hospital=S`) |
| Pacientes | GET | `/pacientes/{paciente_id}` | auth | `PacienteOut` | By ID |
| Pacientes | POST | `/pacientes/` | auth | `PacienteOut` (201) | Create |
| Pacientes | PATCH | `/pacientes/{paciente_id}` | auth | `PacienteOut\|dict` | Update/activar/desactivar/expediente |
| Pacientes | PATCH | `/pacientes/{paciente_id}/limpiar-cui` | auth | `PacienteOut` | Limpiar CUI |
| Pacientes | DELETE | `/pacientes/{paciente_id}/eliminar-permanente` | admin | 204 | Hard delete |
| Pacientes | GET | `/pacientes/debug/count` | auth | dict | Conteo |
| Pacientes | GET | `/pacientes/expediente/{expediente}` | auth | `PacienteContacto` | By expediente |
| Pacientes | GET | `/pacientes/duplicados/nombres-similares` | auth | dict | Trigram/soundex |
| Pacientes | POST | `/pacientes/merge` | auth | dict | Merge duplicados (⚠️ ver nota de seguridad: debería ser admin) |
| Pacientes | POST | `/pacientes/madre-hijo/{madre_id}` | auth | `PacienteOut` (201) | Crear desde madre |
| Consultas | GET | `/consultas/` | auth | `ConsultaListResponse` | List (15+ filtros) |
| Consultas | GET | `/pacientes/buscar` | auth | `PacienteListResponse` | Búsqueda compartida de pacientes para recepción |
| Consultas | GET | `/consultas/{consulta_id}` | auth | `ConsultaOut` | By ID |
| Consultas | PATCH | `/consultas/sincronizar-indicadores` | auth | dict | Sync indicadores |
| Consultas | PATCH | `/consultas/{consulta_id}` | auth | `ConsultaOut` | Update |
| Consultas | PATCH | `/consultas/{consulta_id}/reasignar-paciente` | admin | `ConsultaOut` | Reasignar paciente |
| Consultas | POST | `/consultas/registro` | auth | `RegistroConsultaOut` (201) | Nueva consulta |
| Consultas | GET | `/consultas/pacienteId/{paciente_id}` | auth | `List[ConsultaHistoriaResumidaOut]` | By patient |
| Consultas | DELETE | `/consultas/{consulta_id}` | auth | `ConsultaOut` | Desactivar |
| Consultas | DELETE | `/consultas/{consulta_id}/eliminar` | admin | dict | Hard delete |
| Ciclos | GET | `/ciclos/consulta/{consulta_id}` | auth | `List[CicloConsulta]` | By consulta |
| Ciclos | GET | `/ciclos/{ciclo_id}` | auth | `CicloOut` | By ID |
| Ciclos | POST | `/ciclos/` | auth | `CicloConsulta` (201) | Create |
| Citas | POST | `/citas/` | auth | `CitaResponse` (201) | Create |
| Citas | GET | `/citas/` | auth | `CitaListResponse` | List (filtros: id, expediente, paciente_id, especialidad, fecha_cita) |
| Citas | GET | `/citas/paciente/{paciente_id}` | auth | `List[CitaResponse]` | By patient |
| Citas | GET | `/citas/disponibles` | auth | `List[CitasPorFechaRazon]` | Disponibles |
| Citas | GET | `/citas/{cita_id}` | auth | `CitaResponse` | By ID |
| Citas | PUT | `/citas/{cita_id}` | auth | `CitaResponse` | Update |
| Citas | DELETE | `/citas/{cita_id}` | auth | dict | Soft delete |
| Medicos | POST | `/personal-atencion/` | admin | `PersonalAtencionOut` (201) | Create |
| Medicos | GET | `/personal-atencion/` | auth | `PersonalAtencionListResponse` | List (filtros: id, activo, nombre, colegiado, especialidad) |
| Medicos | GET | `/personal-atencion/{personal_atencion_id}` | auth | `PersonalAtencionOut` | By ID |
| Medicos | PUT | `/personal-atencion/{personal_atencion_id}` | admin | `PersonalAtencionOut` | Update |
| Medicos | DELETE | `/personal-atencion/{personal_atencion_id}` | admin | 204 | Delete |
| Nac. Legacy | GET | `/nacimientos-legacy/` | auth | `List[NacimientoLegacyResponse]` | List (filtros: id, madre, doc, fecha) |
| Nac. Legacy | PUT | `/nacimientos-legacy/{id}` | auth | `NacimientoLegacyResponse` | Update |
| Const. Nac. | POST | `/constancias-nacimiento/` | auth | `ConstanciaNacimientoResponse` (201) | Create |
| Const. Nac. | GET | `/constancias-nacimiento/` | auth | `ConstanciaNacimientoListResponse` | List (6 filtros) |
| Const. Nac. | GET | `/constancias-nacimiento/historial/{constancia_id}` | auth | `list[...HistorialResponse]` | Historial |
| Const. Nac. | GET | `/constancias-nacimiento/{constancia_id}` | auth | `ConstanciaNacimientoResponse` | By ID |
| Const. Nac. | PUT | `/constancias-nacimiento/{constancia_id}` | auth | `ConstanciaNacimientoResponse` | Update (guarda historial) |
| Const. Nac. | PATCH | `/constancias-nacimiento/{constancia_id}/estado-informe` | auth | `ConstanciaNacimientoResponse` | Cambia estado_informe (entregado/reimpreso) |
| Const. Nac. | DELETE | `/constancias-nacimiento/{constancia_id}` | admin | dict | Delete |
| Correlativos | POST | `/correlativos/expediente` | auth | dict (201) | EXP-YYYY-###### |
| Correlativos | POST | `/correlativos/emergencia` | auth | dict (201) | EMERG-###### |
| Correlativos | POST | `/correlativos/constancia_nacimiento` | auth | dict (201) | CN-###### |
| Correlativos | POST | `/correlativos/constancia_defuncion` | auth | dict (201) | DF-###### |
| Correlativos | POST | `/correlativos/constancia_medica` | auth | dict (201) | CM-###### |
| Municipios | GET | `/municipios/` | public | `MunicipioListResponse` | List (filtros: q, codigo, municipio, departamento, vecindad) |
| Municipios | POST | `/municipios/` | admin | `MunicipioSchema` (201) | Create |
| Municipios | PUT | `/municipios/{codigo}` | admin | `MunicipioSchema` | Update |
| Municipios | DELETE | `/municipios/{codigo}` | admin | 204 | Delete |
| Municipios | GET | `/municipios/departamentos` | public | `List[DepartamentoOut]` | Departamentos distinct |
| Paises | GET | `/paises/` | public | `List[PaisOut]` | All ISO countries |
| Paises | GET | `/paises/select` | public | `List[PaisSelect]` | For select/autocomplete |
| Paises | GET | `/paises/{codigo}` | public | `PaisOut` | By ISO code |
| RENAP | GET | `/renap/persona` | auth | `RespuestaRenap` | By CUI or names+dob |
| Prestamos | POST | `/prestamos/` | auth | `PrestamoSchema` | Create |
| Prestamos | GET | `/prestamos/` | auth | `PrestamoListResponse` | List (6 filtros) |
| Prestamos | GET | `/prestamos/{prestamo_id}` | auth | `PrestamoSchema` | By ID |
| Prestamos | PUT | `/prestamos/{prestamo_id}` | auth | `PrestamoSchema` | Update (devuelve si fecha_devolucion) |
| Prestamos | DELETE | `/prestamos/{prestamo_id}` | auth | dict | Desactivar |
| Procedimientos | GET | `/catalogo-procedimientos/` | auth | `CatalogoProcedimientoListResponse` | Catálogo paginado (filtros: q, especialidad_ref, activo) |
| Procedimientos | GET | `/catalogo-procedimientos/{id}` | auth | `CatalogoProcedimientoOut` | Catálogo by ID |
| Procedimientos | POST | `/catalogo-procedimientos/` | admin | `CatalogoProcedimientoOut` | Crear en catálogo |
| Procedimientos | PATCH | `/catalogo-procedimientos/{id}` | admin | `CatalogoProcedimientoOut` | Update catálogo |
| Procedimientos | DELETE | `/catalogo-procedimientos/{id}` | admin | dict | Desactivar catálogo |
| Procedimientos | GET | `/procedimientos/` | auth | `ProcedimientosListResponse` | List realizados (5 filtros) |
| Procedimientos | GET | `/procedimientos/reporte` | auth | dict | Reporte agregado |
| Procedimientos | GET | `/procedimientos/{id}` | auth | `ProceMedicoResponse` | Realizado by ID |
| Procedimientos | POST | `/procedimientos/` | auth | `ProceMedicoOut` (201) | Create realizado |
| Procedimientos | PUT | `/procedimientos/{id}` | auth | `ProceMedicoOut` | Update realizado |
| Procedimientos | DELETE | `/procedimientos/{id}` | admin | dict | Delete realizado |
| Procedimientos | GET | `/procedimientos/estadisticas/resumen` | auth | dict | Stats por año/mes |
| Eventos | GET | `/eventos/` | auth | `EventoConsultaList` | List (4 filtros) |
| Eventos | GET | `/eventos/{evento_id}` | auth | `EventoConsultaOut` | By ID |
| Eventos | POST | `/eventos/` | auth | `EventoConsultaOut` (201) | Create (ingreso/evolucion/egreso) |
| Eventos | PATCH | `/eventos/{evento_id}` | auth | `EventoConsultaOut` | Update |
| Eventos | DELETE | `/eventos/{evento_id}` | auth | 204 | Delete |
| Estadisticas | GET | `/estadisticas/consultas/pacientesAtendidos` | auth | `PacientesAtendidosResponse` | Pacientes atendidos por tipo, especialidad y sexo (req: `desde`, `hasta`) |
| Estadisticas | GET | `/estadisticas/consultas/hospitalizacion-infantil` | auth | `HospitalizacionInfantilResponse` | Hospitalizaciones infantiles >28d y <5años (req: `desde`, `hasta`) |
| Estadisticas | GET | `/estadisticas/consultas/promedioDiario` | auth | `PromedioDiarioResponse` | Promedio diario de consultas por especialidad (req: `desde`, `hasta`) |
| Estadisticas | GET | `/estadisticas/consultas/personal-hospital` | auth | `PersonalHospitalResponse` | Consultas de personal del hospital (filtro `datos_extra.socioeconomicos.personal_hospital=S`, req: `desde`, `hasta`) |
| Estadisticas | GET | `/estadisticas/consultas/estudiante-publico` | auth | `EstudiantePublicoResponse` | Consultas de estudiantes públicos (filtro `datos_extra.socioeconomicos.estudiante_publico=S`, req: `desde`, `hasta`) |
| Estadisticas | GET | `/estadisticas/consultas/reingresos` | auth | `ReingresoResponse` | Reingresos hospitalarios clasificados (<8d / complicaciones). req: `desde`, `hasta` |
| Estadisticas | GET | `/estadisticas/consultas/reingresos-tipo3` | auth | `ConsultaListResponse` | Reingresos tipo 3 paginados (filtros: `skip`, `limit`) |
| Estadisticas | GET | `/estadisticas/consultas/mayores-a-7-dias` | auth | `ConsultaListResponse` | Consultas activas con >7 días desde fecha_consulta, incluye `dias_acumulados` (filtros: `skip`, `limit`) |
| Estadisticas | GET | `/estadisticas/consultas/indicadores` | auth | `IndicadoresConsultasResponse` | Resumen del jsonb `consultas.indicadores` (req: `desde`, `hasta`; opt: `tipo_consulta`, `especialidad`, `top_referencias`) |
| Estadisticas | GET | `/estadisticas/consultas/referencias` | auth | `ReferenciasResponse` | Lista paginada + resumen de referencias `viene_referido_de`/`va_referido_a` (req: `desde`, `hasta`; opt: `tipo_consulta`, `especialidad`, `skip`, `limit`) |
| Estadisticas | GET | `/estadisticas/nacimientos` | auth | `NacimientosStatsResponse` | Estadísticas de nacimientos por sexo/estado, clase de parto, clasificación y trabajo de parto (req: `desde`, `hasta`) |
| Totales | GET | `/totales/` | auth | `TotalesResponse` | KPIs dashboard (7 indicadores: pacientes totales/activos, consultas totales/día, COEX/hosp/emerg del día). Opcional: `fecha` |
| Chat | POST | `/chat/consulta` | auth | `ChatResponse` | Consulta NL→SQL (read-only, LLM genera SELECT). Rate: 10/min |
| Chat | GET | `/chat/tablas` | auth | `List[TablaInfo]` | Lista tablas disponibles con descripción |
| Chat | GET | `/chat/tablas` | auth | `List[TablaInfo]` | Lista tablas disponibles con descripción |
| Audit | GET | `/audit-log/` | admin | dict (paginated) | Logs (filtros: tabla, username, desde, hasta) |
| Defunciones | POST | `/defunciones/` | auth | `DefuncionOut` (201) | Create |
| Defunciones | POST | `/defunciones/registrar/{paciente_id}` | auth | `DefuncionOut` (201) | Registrar y marcar paciente F |
| Defunciones | GET | `/defunciones/` | auth | `DefuncionListResponse` | List (filtros: q, expediente, paciente_id, fecha, es_fetal, estado) |
| Defunciones | GET | `/defunciones/pacientes` | auth | `PacientesFallecidosResponse` | Buscar pacientes fallecidos |
| Defunciones | POST | `/defunciones/sincronizar` | auth | dict | Sincronizar desde estado pacientes |
| Defunciones | GET | `/defunciones/{defuncion_id}` | auth | `DefuncionOut` | By ID |
| Defunciones | PATCH | `/defunciones/{defuncion_id}` | auth | `DefuncionOut` | Update |
| Defunciones | DELETE | `/defunciones/{defuncion_id}` | auth | 204 | Delete |
| Censo Camas | POST | `/censo-camas/` | auth | `CensoCamasOut` (201) | Create registro |
| Censo Camas | POST | `/censo-camas/upsert` | auth | `CensoCamasOut` | Upsert |
| Censo Camas | POST | `/censo-camas/bulk` | auth | dict (201) | Bulk create |
| Censo Camas | POST | `/censo-camas/importar-csv` | auth | dict | Importar CSV (formato largo: una fila por fecha+servicio+sexo) |
| Censo Camas | POST | `/censo-camas/importar-csv-transversal` | auth | dict | Importar CSV (formato matriz: 2 encabezados + una fila por variable; nombres largos de servicio resueltos por alias contra `encamamiento`) |
| Censo Camas | DELETE | `/censo-camas/eliminar-por-periodo` | admin | `CensoCamasEliminarPorPeriodoResponse` | Borra el rango `desde`/`hasta` (inclusive). 422 si `desde > hasta`, 404 si el periodo está vacío |
| Censo Camas | GET | `/censo-camas/` | auth | `CensoCamasListResponse` | List (filtros: fecha, servicio) |
| Censo Camas | GET | `/censo-camas/resumen/{fecha}` | auth | `CensoDiarioResumen` | Resumen diario |
| Censo Camas | GET | `/censo-camas/estadisticas` | auth | `CensoEstadisticasResponse` | Stats (desde, hasta) |
| Censo Camas | GET | `/censo-camas/{registro_id}` | auth | `CensoCamasOut` | By ID |
| Censo Camas | PUT | `/censo-camas/{registro_id}` | auth | `CensoCamasOut` | Update |
| Censo Camas | DELETE | `/censo-camas/{registro_id}` | auth | 204 | Delete |
| CIE-10 | GET | `/cie10/catalogo` | auth | dict | Descargar/asegurar catálogo |
| CIE-10 | GET | `/cie10/buscar` | auth | dict | Buscar (q, nivel, limit, offset) |
| CIE-10 | POST | `/cie10/sugerir` | auth | dict | Sugerir códigos con LLM |
| Encamamiento | POST | `/encamamiento/` | public | `EncamamientoOut` (201) | Create servicio |
| Encamamiento | GET | `/encamamiento/` | public | `List[EncamamientoOut]` | List (filtro: activo) |
| Encamamiento | GET | `/encamamiento/{servicio_id}` | public | `EncamamientoOut` | By ID |
| Encamamiento | PATCH | `/encamamiento/{servicio_id}` | public | `EncamamientoOut` | Update |
| Encamamiento | DELETE | `/encamamiento/{servicio_id}` | public | 204 | Delete |
| Nacimientos | POST | `/nacimientos/` | auth | `NacimientoOut` (201) | Create (solo requiere `paciente_id`) |
| Nacimientos | POST | `/nacimientos/desde-paciente/{paciente_id}` | auth | `NacimientoOut` (201) | Desde paciente (lee neonatales de `pacientes.datos_extra`) |
| Nacimientos | GET | `/nacimientos/` | auth | `NacimientoListResponse` | List (6 filtros, JOIN con pacientes) |
| Nacimientos | GET | `/nacimientos/{nacimiento_id}` | auth | `NacimientoOut` | By ID (incluye `neonatales` + `paciente` del JOIN) |
| Nacimientos | PATCH | `/nacimientos/{nacimiento_id}` | auth | `NacimientoOut` | Update (solo `madre_id`) |
| Nacimientos | PATCH | `/nacimientos/{nacimiento_id}/neonatales` | auth | `NacimientoOut` | Actualiza neonatales y recomputa |
| Nacimientos | DELETE | `/nacimientos/{nacimiento_id}` | auth | 204 | Delete |
| Nacimientos | POST | `/nacimientos/sincronizar` | auth | dict | Sincronizar madre-hijo + legacy |
| Nacimientos | GET | `/nacimientos/referenciar-legacy` | auth | `LegacyReferenceResponse` | Referenciar legacy |
| Nacimientos | POST | `/nacimientos/recomputar` | auth | dict | Recomputa peso_gramos, clasificacion, trabajo_parto |
| SIGSA-3 | GET | `/sigsa3/` | auth | `List[Sigsa3Out]` | List (9 filtros: personal_salud, fecha_consulta, historia_clinica, nombre, sexo, tipo_consulta, especialidad, cie10, q) |
| SIGSA-3 | GET | `/sigsa3/{id}` | auth | `Sigsa3Out` | By ID |
| SIGSA-3 | POST | `/sigsa3/` | auth | `Sigsa3Out` (201) | Create |
| SIGSA-3 | PUT | `/sigsa3/{id}` | auth | `Sigsa3Out` | Update |
| SIGSA-3 | DELETE | `/sigsa3/{id}` | auth | 204 | Delete |
| SIGSA-3 | POST | `/sigsa3/importar-excel` | auth | dict (201) | Importar desde Excel (mapea columnas españolas, detecta tipo_consulta por columnas X) |
| SIGSA-3 | POST | `/sigsa3/eliminar-por-ids` | admin | dict (200) | Eliminar registros por IDs |
| SIGSA-3 | POST | `/sigsa3/eliminar-por-periodo` | admin | dict (200) | Eliminar registros por rango de fechas |
| SIGSA-3 | POST | `/sigsa3/asociar-medico` | auth | dict (200) | Asociar medico_id por personal_salud → medicos.nombre |
| SIGSA-3 | POST | `/sigsa3/asociar-todo` | auth | dict (200) | Pipeline completo: paciente → medico → consulta (5 pasos con pandas) |

## Estadísticas y Reportes

Módulo centralizado en `modules/estadisticas/`. Todos los endpoints devuelven JSON con `titulo`, `desde`, `hasta`, `datos`, `total_general` y `generado_en`.

```bash
# Autenticación requerida para todos los endpoints
TOKEN=$(curl -s -X POST https://host/fah/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"user","password":"pass"}' | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")
AUTH="Authorization: Bearer $TOKEN"
```

### Consultas por rango de fechas (requieren `desde` y `hasta` en YYYY-MM-DD)

```bash
# Pacientes atendidos agrupados por tipo_consulta, especialidad y sexo
curl -H "$AUTH" "https://host/fah/estadisticas/consultas/pacientesAtendidos?desde=2025-01-01&hasta=2025-12-31"

# Hospitalizaciones infantiles (>28 días y <5 años) solo tipo_consulta=2
curl -H "$AUTH" "https://host/fah/estadisticas/consultas/hospitalizacion-infantil?desde=2025-01-01&hasta=2025-12-31"

# Promedio diario de consultas por especialidad (con desglose por tipo)
curl -H "$AUTH" "https://host/fah/estadisticas/consultas/promedioDiario?desde=2025-01-01&hasta=2025-12-31"

# Consultas de personal del hospital (filtra datos_extra.socioeconomicos.personal_hospital=S)
curl -H "$AUTH" "https://host/fah/estadisticas/consultas/personal-hospital?desde=2025-01-01&hasta=2025-12-31"

# Consultas de estudiantes públicos (filtra datos_extra.socioeconomicos.estudiante_publico=S)
curl -H "$AUTH" "https://host/fah/estadisticas/consultas/estudiante-publico?desde=2025-01-01&hasta=2025-12-31"

# Reingresos hospitalarios clasificados en <8 días y por complicaciones
curl -H "$AUTH" "https://host/fah/estadisticas/consultas/reingresos?desde=2025-01-01&hasta=2025-12-31"
```

### Consultas paginadas (usan `skip`/`limit`)

```bash
# Reingresos tipo 3 (delegado a consultas.service)
curl -H "$AUTH" "https://host/fah/estadisticas/consultas/reingresos-tipo3?skip=0&limit=50"

# Consultas activas con más de 30 días de antigüedad
curl -H "$AUTH" "https://host/fah/estadisticas/consultas/mayores-a-7-dias?skip=0&limit=50"
```

### Indicadores de consulta (jsonb `consultas.indicadores`)

```bash
# Resumen de las 12 banderas del mes, con pacientes distintos y desglose por tipo
curl -H "$AUTH" "https://host/fah/estadisticas/consultas/indicadores?desde=2026-09-01&hasta=2026-09-30"

# Acotado a emergencias y con más referencias listadas
curl -H "$AUTH" "https://host/fah/estadisticas/consultas/indicadores?desde=2026-09-01&hasta=2026-09-30&tipo_consulta=3&top_referencias=25"
```

Convención de valores: `personal_hospital` se persiste como `S`/`N`/`null`
(validador en `modules/consultas/schemas.py`) y el resto de banderas como
booleanos `true`/`false`. El reporte cuenta como **marcada** tanto `true` como
`S`, y separa `sin_valor` (null o cadena vacía) porque **no equivale a un
negativo** — 1,089 consultas de septiembre 2026 tienen `personal_hospital` en
`null`. `viene_referido` y `fue_referido` son texto libre, no banderas: el
reporte los devuelve en `referencias` con su ranking.

> Nota: `/estadisticas/consultas/personal-hospital` y `/estudiante-publico` leen
> `sigsa3_registros`, no `consultas.indicadores`, así que sus totales difieren
> del reporte de indicadores (SIGSA-3 solo cubre lo normalizado).

### Referencias (jsonb `consultas.indicadores`)

```bash
# Lista paginada de consultas con referencia + resumen por institucion
curl -H "$AUTH" "https://host/fah/estadisticas/consultas/referencias?desde=2026-09-01&hasta=2026-09-30"

# Solo detalle paginado
curl -H "$AUTH" "https://host/fah/estadisticas/consultas/referencias?desde=2026-09-01&hasta=2026-09-30&skip=0&limit=50"
```

Devuelve `lista` (las consultas que traen referencia, paginada) y `resumen`
(agrupado por institución), más `cobertura` con cuántas consultas del rango
tienen y no tienen referencia.

Convención de claves: el reporte lee `viene_referido_de` y `va_referido_a`, con
fallback a `viene_referido` y `fue_referido`. En la base actual **las claves
`_de`/`_a` están vacías** y todo el dato histórico vive en
`viene_referido`/`fue_referido`, así que el fallback es el que produce los
resultados; la columna de la lista mantiene ambos pares para no perder
información si se migran las claves.

El resumen normaliza con `unaccent(upper(btrim(...)))`, de modo que
`cap de patzun`, `CAP DE PATZUN` y `TECPÁN`/`TECPAN` caen en una sola
institución. Cada grupo expone `variantes` con los textos crudos capturados y
sus conteos. Quedan separados los casi-duplicados que difieren en una palabra
(`CAP DE PATZUN` vs `CAP PATZUN`, 6 vs 3 en septiembre 2026); unirlos exigiría
un catálogo de instituciones, no una normalización de texto.

### Nacimientos

```bash
# Estadísticas de nacimientos: por sexo/estado, clase de parto, clasificación, trabajo de parto
curl -H "$AUTH" "https://host/fah/estadisticas/nacimientos?desde=2025-01-01&hasta=2025-12-31"
```

### SIGSA-3

```bash
# Consultas por especialidad, tipo y sexo (agrupa por especialidad, tipo_consulta, sexo)
curl -H "$AUTH" "https://host/fah/estadisticas/sigsa3/por-especialidad"

# Diagnósticos frecuentes (top 10 por especialidad/sexo, excluye Z:, O:82:9, O:80:9, O:62:0;
# deduplica el mismo dx dentro de una consulta; filas sin consulta_id cuentan individualmente).
# Sin `tipo_consulta` agrupa el total de la especialidad en el rango ("Todos los tipos");
# con `tipo_consulta` ese tipo pasa a ser la agrupación y el filtro.
curl -H "$AUTH" "https://host/fah/estadisticas/sigsa3/dx-frecuentes?desde=2026-11-01&hasta=2026-11-30"
curl -H "$AUTH" "https://host/fah/estadisticas/sigsa3/dx-frecuentes?desde=2026-11-01&hasta=2026-11-30&tipo_consulta=1&especialidad=Medicina%20Interna"
```

### Dashboard KPIs (`modules/totales/`)

```bash
# 7 indicadores en tiempo real (hoy)
curl -H "$AUTH" "https://host/fah/totales/"

# O de una fecha específica
curl -H "$AUTH" "https://host/fah/totales/?fecha=2025-06-15"
```

Retorna:
```json
{
  "totales": [
    {"entidad": "Pacientes Totales", "total": 15000, "icono": "users", "color": "blue"},
    {"entidad": "Pacientes Activos", "total": 12000, "icono": "user-check", "color": "purple"},
    {"entidad": "Consultas Totales", "total": 85000, "icono": "file-medical", "color": "green"},
    {"entidad": "Consultas Hoy", "total": 120, "icono": "calendar-check", "color": "teal"},
    {"entidad": "COEX Hoy", "total": 45, "icono": "stethoscope", "color": "cyan"},
    {"entidad": "Hospitalizaciones Hoy", "total": 30, "icono": "bed", "color": "orange"},
    {"entidad": "Emergencias Hoy", "total": 45, "icono": "ambulance", "color": "red"}
  ],
  "generado_en": "2025-06-23T10:30:00"
}
```

### Procedimientos

```bash
# Reporte agregado de procedimientos realizados
curl -H "$AUTH" "https://host/fah/procedimientos/reporte"

# Estadísticas anuales/mensuales (top 5 procedimientos)
curl -H "$AUTH" "https://host/fah/procedimientos/estadisticas/resumen?anio=2025"
curl -H "$AUTH" "https://host/fah/procedimientos/estadisticas/resumen?anio=2025&mes=6"
```

### Arquitectura del módulo

```
modules/
├── estadisticas/           # Reportes personalizados sobre consultas + pacientes + nacimientos + SIGSA-3
│   ├── router.py           # 11 endpoints, todos auth, SQL raw con text()
│   ├── service.py          # Lógica de negocio con consultas SQL directas
│   └── schemas.py          # Schemas Pydantic de respuesta (sin modelos ORM)
├── totales/                # KPIs del dashboard en tiempo real
│   ├── router.py           # 1 endpoint GET / (fecha opcional), delega a service
│   ├── service.py          # Lógica de negocio SQL con text()
│   └── schemas.py          # TotalesItem + TotalesResponse
└── procedimientos/         # Catálogo + procedimientos realizados
    ├── router.py           # CRUD + GET /reporte + GET /estadisticas/resumen
    ├── models.py           # Procedimiento + ProceMedico (ORM)
    └── schemas.py          # Schemas de solicitud/respuesta
```

## Auth Flow

1. `POST /auth/login` with username+password → returns JWT `access_token`
2. Token validated via `get_current_user` dependency on protected routes
3. Passwords hashed with **Argon2** (memory_cost=65536, time_cost=3, parallelism=4)
4. Token expiry: configured via `ACCESS_TOKEN_EXPIRE_MINUTES` (default 1440 min = 24h)

## Testing Notes

- `pytest tests/ -q` — suite completa (requiere PostgreSQL `hospital` real).
- El rate limit se **desactiva en tests** vía `RATELIMIT_ENABLED=false` (seteado en `tests/conftest.py` antes de importar `main`). Sin esto, el login fixture supera el límite de 10/min y produce una cascada de errores 429.
- Fixtures: `auth_headers` (usuario `test_integration`) y `admin_headers` (usuario `admin`); los endpoints de escritura exigen auth, así que **todo test que mute datos debe pasar headers**.
- `ENVIRONMENT=development` está fijado en `.env`; con Redis ausente la app degrada a memoria con warnings.

## Related Projects

- **hospital3** → Angular 20 PWA frontend (the main consumer of this API)
- **migration_api** → MySQL → PostgreSQL data migration scripts

## Key Config (`.env`)

```
POSTGRES_USER/PASSWORD/HOST/PORT/DB
SECRET_KEY
ACCESS_TOKEN_EXPIRE_MINUTES
MAIL_USERNAME/PASSWORD/FROM/SERVER/PORT
ENVIRONMENT               # development | production (controla caché/Redis y degradación)
REDIS_URL                 # rate limit + cache; en production si está definida y cae, no arranca
FRONTEND_URL
CHAT_LLM_PROVIDER/MODEL/API_KEY
OPENCODE_SERVER_URL/PASSWORD  # Si usas opencode como gateway
```

## Known Debt / Audit Highlights

Ver auditoría senior (2026-10). Prioridades:

1. **CRÍTICO**: `.env` con secretos reales versionado en el repo remoto → rotar `SECRET_KEY`, DB, mail y API keys; purgar del historial.
2. **CRÍTICO**: auto-escalada de privilegios en `PUT /users/{id}` (usuario puede ponerse `role: admin`).
3. **ALTO**: falta rol read-only y ownership; merge y borrados físicos sin admin; `audit-log`/`GET users/{id}` sin admin.
4. **ALTO**: `generar_expediente()` hace `commit()` interno → rompe atomicidad en alta madre-hijo (`modules/expediente/service.py`).
5. **MEDIO**: errores filtran `str(exc)`/`body` (posible PHI) — `core/exceptions.py`; docs públicas; CORS/Hosts laxos.
6. **MEDIO**: dependencias — `pyproject.toml` declara 63 (29 transitivas mal listadas, 14 huérfanas); `pytest`/`rust_engine` no declarados; `requirements.txt` (usado por deploy) trae `numpy`/`et-xmlfile`/`pillow` innecesarias.
7. **MEDIO**: índices base añadidos en migración `089` para `citas`, `prestamos`, `defunciones`, `audit_log` (N+1 y cubrimiento de consultas específicas siguen pendientes).
8. **BAJO**: código muerto eliminado (`sigsa3_optimizado.py`, helpers de `chat/service.py`). Duplicación residual de helpers (`_unaccent_ilike`, parseo de fechas, cálculo de edad) se mantiene hasta tercer uso (regla de tres).
