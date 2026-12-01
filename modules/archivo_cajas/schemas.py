"""Esquemas de entrada/salida del archivo de cajas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ArchivoCajaCreate(BaseModel):
    """El código y el token los asigna el backend, no el cliente."""

    model_config = ConfigDict(extra="forbid")

    titulo: str = Field(min_length=1, max_length=120)
    contenido: str = Field(min_length=1, max_length=2000)

    @field_validator("titulo", "contenido", mode="before")
    @classmethod
    def _recortar(cls, valor):
        return valor.strip() if isinstance(valor, str) else valor


class ArchivoCajaUpdate(BaseModel):
    """Sólo se permite editar texto; códigos quedan fuera del contrato."""

    model_config = ConfigDict(extra="forbid")

    titulo: str | None = Field(default=None, min_length=1, max_length=120)
    contenido: str | None = Field(default=None, min_length=1, max_length=2000)

    @field_validator("titulo", "contenido", mode="before")
    @classmethod
    def _recortar(cls, valor):
        return valor.strip() if isinstance(valor, str) else valor

    @model_validator(mode="after")
    def _alMenosUnCampo(self):
        if self.titulo is None and self.contenido is None:
            raise ValueError("Debe enviar titulo y/o contenido")
        return self


class ArchivoCajaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    codigo: str
    token_publico: str
    titulo: str
    contenido: str
    activo: bool
    created_at: datetime
    updated_at: datetime


class ArchivoCajaPublicOut(BaseModel):
    """Detalle expuesto al escanear el QR; no incluye el token."""

    model_config = ConfigDict(from_attributes=True)

    codigo: str
    titulo: str
    contenido: str
    updated_at: datetime


class ArchivoCajaListResponse(BaseModel):
    total: int
    items: list[ArchivoCajaOut]
