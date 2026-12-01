"""Modelo ORM del archivo de cajas."""

from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text, func

from core.database import Base


class ArchivoCajaModel(Base):
    """Caja registrada con códigos estables y contenido editable.

    `codigo` alimenta el Code128 y `token_publico` la URL del QR. Ninguno de
    los dos debe cambiar cuando se edita `titulo` o `contenido`.
    """

    __tablename__ = "archivo_cajas"

    id = Column(Integer, primary_key=True, index=True)
    codigo = Column(String(32), nullable=False, unique=True, index=True)
    token_publico = Column(String(64), nullable=False, unique=True, index=True)
    titulo = Column(String(120), nullable=False)
    contenido = Column(Text, nullable=False)
    activo = Column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
        index=True,
    )
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
