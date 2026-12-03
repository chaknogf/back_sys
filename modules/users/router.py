from fastapi import APIRouter, Depends, HTTPException, Request, status, BackgroundTasks, Query
from sqlalchemy.orm import Session
from typing import Optional
from urllib.parse import urlencode

from core.database import get_db
from core.limiter import limiter
from core.security import (
    Role,
    create_password_reset_token,
    get_current_user,
    require_role,
)
from core.config import APP_BASE_URL
from .models import UserModel
from .schemas import (
    UserCreate,
    UserResponse,
    UserSelfUpdate,
    UserAdminUpdate,
    UsersList,
    SolicitarRecuperacion,
    ConfirmarRecuperacion,
)
from .service import (
    list_users,
    get_user_by_id,
    create_user,
    update_user,
    delete_user,
    confirmar_recuperacion,
    send_welcome_email,
    send_reset_password_email,
)

router = APIRouter(prefix="/users", tags=["Usuarios"])


@router.get("/", response_model=UsersList)
def listar_usuarios(
    username: Optional[str] = None,
    id: Optional[int] = None,
    email: Optional[str] = None,
    rol: Optional[str] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(require_role(Role.ADMIN))
):
    filters = {k: v for k, v in {"id": id, "username": username, "email": email, "rol": rol}.items() if v is not None}
    return list_users(db, filters, skip, limit)


@router.get("/{user_id}", response_model=UserResponse)
def obtener_usuario(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(require_role(Role.ADMIN))
):
    return get_user_by_id(db, user_id)


@router.post("/", response_model=UserResponse, status_code=201)
async def crear_usuario(
    user_data: UserCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(require_role(Role.ADMIN))
):
    nuevo_usuario = create_user(db, user_data)
    background_tasks.add_task(send_welcome_email, nuevo_usuario)
    return nuevo_usuario


@router.put("/{user_id}", response_model=UserResponse)
def actualizar_usuario(
    user_id: int,
    update_data: UserAdminUpdate,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    # La autoridad real está en `update_user`: descarta `role`/`estado` si el
    # solicitante no es admin y bloquea la edición de otros perfiles.
    if current_user.role != "admin" and current_user.id != user_id:
        raise HTTPException(status_code=403, detail="No autorizado")
    return update_user(db, user_id, update_data, current_user=current_user)


@router.patch("/me", response_model=UserResponse)
def actualizar_mi_perfil(
    update_data: UserSelfUpdate,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    """Auto-edición segura de perfil: nunca acepta `role` ni `estado`."""
    return update_user(db, current_user.id, update_data, current_user=current_user)


@router.post("/recuperar/solicitar")
@limiter.limit("30/minute")
def solicitar_restablecer(
    request: Request,
    data: SolicitarRecuperacion,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """Envía un enlace de restablecimiento al correo registrado (si existe).

    Devuelve siempre el mismo mensaje para no revelar qué correos están
    registrados (evita enumeración de usuarios).
    """
    usuario = (
        db.query(UserModel)
        .filter(UserModel.email.ilike(data.email))
        .first()
    )
    if usuario:
        token = create_password_reset_token(usuario.email)
        query = urlencode({"token": token, "email": usuario.email})
        link = f"{APP_BASE_URL}/resetpass?{query}"
        background_tasks.add_task(
            send_reset_password_email, usuario.email, usuario.nombre, link
        )
    return {
        "message": (
            "Si el correo está registrado, recibirás un enlace para "
            "restablecer tu contraseña. Revisa tu bandeja de entrada."
        )
    }


@router.post("/recuperar/confirmar")
def confirmar_restablecer(
    data: ConfirmarRecuperacion,
    db: Session = Depends(get_db),
):
    return confirmar_recuperacion(db, data.email, data.token, data.password)


@router.delete("/{user_id}", status_code=204)
def eliminar_usuario(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(require_role(Role.ADMIN))
):
    if current_user.id == user_id:
        raise HTTPException(status_code=400, detail="No puedes eliminarte a ti mismo")
    delete_user(db, user_id)
    return None
