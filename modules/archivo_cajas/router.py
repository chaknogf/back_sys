"""Rutas del archivo de cajas.

La lectura pública se resolvió con token opaco para que el QR pueda mostrar el
contenido vigente sin exponer IDs consecutivos ni exigir sesión al escanear.
"""

from html import escape

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from core.dependencies import get_current_user, get_db
from core.security import Role, require_min_level, role_level
from modules.users.models import UserModel

from .schemas import (
    ArchivoCajaCreate,
    ArchivoCajaListResponse,
    ArchivoCajaOut,
    ArchivoCajaPublicOut,
    ArchivoCajaUpdate,
)
from . import service as svc

router = APIRouter(prefix="/archivo-cajas", tags=["Archivo de cajas"])

_escritor = Depends(require_min_level(role_level(Role.EDITOR)))


@router.get("/publico/{token_publico}/ver", response_class=HTMLResponse, include_in_schema=False)
def ver_publico(token_publico: str, db: Session = Depends(get_db)):
    """Página legible que abre el QR; muestra el contenido vigente sin login."""
    caja = svc.obtener_publico(db, token_publico)
    titulo = escape(caja.titulo)
    contenido = escape(caja.contenido).replace("\n", "<br>")
    codigo = escape(caja.codigo)
    actualizado = caja.updated_at.strftime("%d/%m/%Y %H:%M")
    return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{titulo} · CajaQR</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; padding: 1rem; font-family: system-ui, sans-serif;
         background: #f4f1ec; color: #1d1a17; line-height: 1.5; }}
  main {{ max-width: 36rem; margin: 0 auto; background: #fffdf9;
          border-radius: 20px; padding: 1.5rem; box-shadow: 0 12px 40px rgba(0,0,0,.1); }}
  .kicker {{ margin: 0; color: #1f7a6e; font-size: .72rem; font-weight: 700;
             letter-spacing: .12em; text-transform: uppercase; }}
  h1 {{ margin: .5rem 0; font-size: 1.6rem; line-height: 1.2; overflow-wrap: anywhere; }}
  .code {{ display: inline-block; margin: 0 0 1rem; padding: .35rem .6rem; border-radius: 8px;
           background: #efe9e0; font-family: ui-monospace, monospace; font-size: .85rem; }}
  .content {{ white-space: normal; overflow-wrap: anywhere; border-top: 1px solid #e5ded3;
              padding-top: 1rem; }}
  footer {{ margin-top: 1.5rem; color: #665f57; font-size: .78rem; }}
</style>
</head>
<body>
<main>
  <p class="kicker">Documento de consulta</p>
  <h1>{titulo}</h1>
  <p class="code">{codigo}</p>
  <div class="content">{contenido}</div>
  <footer>Solo lectura · actualizado el {actualizado}</footer>
</main>
</body>
</html>"""


@router.get("/publico/{token_publico}", response_model=ArchivoCajaPublicOut)
def obtener_publico(token_publico: str, db: Session = Depends(get_db)):
    """Detalle JSON del QR; no requiere autenticación."""
    return svc.obtener_publico(db, token_publico)


@router.get("/", response_model=ArchivoCajaListResponse)
def listar(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=200),
    db: Session = Depends(get_db),
    _: UserModel = Depends(get_current_user),
):
    return svc.listar(db, skip=skip, limit=limit)


@router.get("/{caja_id}", response_model=ArchivoCajaOut)
def obtener(
    caja_id: int,
    db: Session = Depends(get_db),
    _: UserModel = Depends(get_current_user),
):
    return svc.obtener(db, caja_id)


@router.post(
    "/",
    response_model=ArchivoCajaOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[_escritor],
)
def crear(
    data: ArchivoCajaCreate,
    db: Session = Depends(get_db),
    _: UserModel = Depends(get_current_user),
):
    return svc.crear(db, data)


@router.put("/{caja_id}", response_model=ArchivoCajaOut, dependencies=[_escritor])
def actualizar(
    caja_id: int,
    data: ArchivoCajaUpdate,
    db: Session = Depends(get_db),
    _: UserModel = Depends(get_current_user),
):
    return svc.actualizar(db, caja_id, data)
