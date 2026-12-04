import logging
from urllib.parse import urlencode

from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from core.config import APP_BASE_URL
from core.security import (
    create_password_reset_token,
    hash_password,
    verify_password_reset_token,
)
from modules.users.models import UserModel
from modules.users.schemas import UserCreate
from core.mail import mail_config
from fastapi_mail import FastMail, MessageSchema, MessageType

logger = logging.getLogger(__name__)


def build_password_reset_link(
    email: str, *, expires_minutes: int | None = None
) -> str:
    """Construye el enlace público de restablecimiento con token y correo.

    Centraliza la generación para que la recuperación y el correo de bienvenida
    usen siempre el mismo `APP_BASE_URL` (con el subpath `/medicapp`).
    """
    token_kwargs = {} if expires_minutes is None else {"expires_minutes": expires_minutes}
    token = create_password_reset_token(email, **token_kwargs)
    query = urlencode({"token": token, "email": email})
    return f"{APP_BASE_URL}/resetpass?{query}"


def list_users(db: Session, filters: dict, skip: int = 0, limit: int = 50):
    query = db.query(UserModel)
    if filters.get("id") is not None:
        query = query.filter(UserModel.id == filters["id"])
    if filters.get("username"):
        query = query.filter(UserModel.username.ilike(f"%{filters['username']}%"))
    if filters.get("email"):
        query = query.filter(UserModel.email.ilike(f"%{filters['email']}%"))
    if filters.get("rol"):
        query = query.filter(UserModel.role == filters["rol"])
    total = query.count()
    usuarios = query.offset(skip).limit(limit).all()
    return {"total": total, "usuarios": usuarios}


def get_user_by_id(db: Session, user_id: int):
    usuario = db.query(UserModel).filter(UserModel.id == user_id).first()
    if not usuario:
        raise HTTPException(status_code=404, detail=f"Usuario con ID {user_id} no encontrado")
    return usuario


def create_user(db: Session, user_data: UserCreate):
    """Crea cuentas inactivas; el usuario define su contraseña mediante recuperación."""
    if db.query(UserModel).filter(UserModel.username == user_data.username).first():
        raise HTTPException(status_code=400, detail="Username ya existe")
    if db.query(UserModel).filter(UserModel.email == user_data.email).first():
        raise HTTPException(status_code=400, detail="Email ya registrado")
    nuevo_usuario = UserModel(
        **user_data.model_dump(),
        password=hash_password("TEMP_DISABLED"),
        estado="I",
        role="regular",
    )
    db.add(nuevo_usuario)
    db.commit()
    db.refresh(nuevo_usuario)
    return nuevo_usuario


# Campos que únicamente un administrador puede modificar. Se filtran por
# lista blanca en `update_user`, sin importar qué esquema o payload reciba.
CAMPOS_SOLO_ADMIN = frozenset({"role", "estado"})


def update_user(db: Session, user_id: int, update_data, current_user: UserModel):
    """Actualiza un usuario aplicando una lista blanca estricta.

    Un solicitante que no sea `admin` no puede modificar el perfil de otro
    usuario ni cambiar los campos privilegiados (`role`, `estado`), aunque el
    payload los incluya: se descartan por código y se registra el intento.
    """
    usuario = db.query(UserModel).filter(UserModel.id == user_id).first()
    if not usuario:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")

    es_admin = getattr(current_user, "role", None) == "admin"
    if not es_admin and current_user.id != usuario.id:
        raise HTTPException(status_code=403, detail="No autorizado")

    datos = update_data.model_dump(exclude_unset=True)

    if not es_admin:
        bloqueados = CAMPOS_SOLO_ADMIN.intersection(datos)
        for campo in bloqueados:
            datos.pop(campo)
        if bloqueados:
            logger.warning(
                "Intento de escalar privilegios: usuario %s (role=%s) intentó "
                "modificar %s en /users/%s; campos descartados",
                current_user.id,
                getattr(current_user, "role", None),
                sorted(bloqueados),
                user_id,
            )

    for key, value in datos.items():
        if key == "password" and value:
            setattr(usuario, key, hash_password(value))
        else:
            setattr(usuario, key, value)
    db.commit()
    db.refresh(usuario)
    return usuario


def delete_user(db: Session, user_id: int):
    usuario = db.query(UserModel).filter(UserModel.id == user_id).first()
    if not usuario:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    db.delete(usuario)
    db.commit()


def confirmar_recuperacion(db: Session, email: str, token: str, password: str):
    """Valida el token de un solo uso y actualiza la contraseña."""
    token_email = verify_password_reset_token(token)
    if not token_email or token_email.lower() != email.lower():
        raise HTTPException(
            status_code=400,
            detail="El enlace es inválido o ha expirado. Solicita uno nuevo.",
        )
    usuario = (
        db.query(UserModel)
        .filter(UserModel.email.ilike(email))
        .first()
    )
    if not usuario:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    usuario.password = hash_password(password)
    db.commit()
    return {"message": "Contraseña actualizada correctamente"}


async def send_reset_password_email(email: str, nombre: str, link: str):
    """Envía el enlace de restablecimiento de contraseña (fire-and-forget)."""
    try:
        fm = FastMail(mail_config)
        message = MessageSchema(
            subject="Restablece tu contraseña - MedicalApp",
            recipients=[email],
            body=f"""
            <h2>¡Hola {nombre}!</h2>
            <p>Recibimos una solicitud para restablecer la contraseña de tu cuenta en el
            <strong>Sistema Hospitalario Nacional</strong>.</p>
            <p>El enlace es válido por <strong>30 minutos</strong>:</p>
            <p style="text-align:center;">
              <a href="{link}"
                 style="background:#0066cc; color:white; padding:12px 24px;
                        text-decoration:none; border-radius:8px;">
                Restablecer mi contraseña
              </a>
            </p>
            <p style="font-size:12px; color:#777;">
              Si no solicitaste este cambio, ignora este correo y tu contraseña
              seguirá siendo la misma. Si el enlace no funciona, copia y pega en
              tu navegador: <br><code>{link}</code>
            </p>
            """,
            subtype=MessageType.html,
        )
        await fm.send_message(message)
    except Exception as e:
        logger.error("Error enviando correo de recuperación: %s", str(e))


async def send_welcome_email(usuario: UserModel):
    try:
        # La cuenta se crea inactiva y sin contraseña usable, así que el correo
        # debe llevar directo a definirla (no a la portada del sitio).
        link = build_password_reset_link(usuario.email, expires_minutes=60 * 24)
        fm = FastMail(mail_config)
        message = MessageSchema(
            subject="¡Bienvenido a MedicalApp!",
            recipients=[usuario.email],
            body=f"""
            <h2>¡Hola {usuario.nombre}!</h2>
            <p>Tu cuenta ha sido creada exitosamente en el Sistema Hospitalario Nacional.</p>
            <hr>
            <p><strong>Usuario:</strong> <code>{usuario.username}</code></p>
            <p>Para activar tu acceso, define tu contraseña con el siguiente enlace.
            Es válido por <strong>24 horas</strong>:</p>
            <p style="text-align:center;">
              <a href="{link}"
                 style="background:#0066cc; color:white; padding:12px 24px;
                        text-decoration:none; border-radius:8px;">
                Definir mi contraseña
              </a>
            </p>
            <p style="font-size:12px; color:#777;">
              Si el botón no funciona, copia y pega en tu navegador:
              <br><code>{link}</code>
            </p>
            <br>
            <p>¡Gracias por ser parte del equipo que salva vidas!</p>
            """,
            subtype=MessageType.html
        )
        await fm.send_message(message)
    except Exception as e:
        logger.error("Error enviando correo: %s", str(e))
