"""Endpoints autenticados de búsqueda y mantenimiento del registro de pacientes."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import desc
from sqlalchemy.exc import IntegrityError
from typing import Optional
from datetime import datetime, timezone

from core.database import get_db
from core.security import get_current_user, get_current_admin_user
from modules.users.models import UserModel
from modules.audit_log.service import registrar_acceso
from modules.expediente.service import generar_expediente
from .models import PacienteModel
from modules.constancias_nacimiento.models import ConstanciaNacimientoModel
from .schemas import (
    PacienteCreate, PacienteOut, PacienteUpdate, PacienteContacto,
    PacienteListResponse
)
from .service import buscar_pacientes, buscar_neonatales, buscar_personal_hospital, buscar_pacientes_con_consultas_recientes, buscar_pacientes_sin_consultas_recientes, obtener_paciente, crear_paciente, agregar_evento, normalizar_metadatos, obtener_ultimos_pacientes, es_estudiante_publico_en_datos_extra, validar_estudiante_publico
from modules.defunciones.service import actualizar_estado_por_paciente


router = APIRouter(prefix="/pacientes", tags=["Pacientes"])


@router.get("/buscar", response_model=PacienteListResponse)
def buscar_pacientes_compartido(
    q: Optional[str] = Query(None, description="Búsqueda por nombre, CUI, pasaporte o expediente"),
    id: Optional[int] = Query(None),
    cui: Optional[str] = Query(None),
    expediente: Optional[str] = Query(None),
    documento: Optional[str] = Query(None, description="Documento registrado en una consulta"),
    nombre: Optional[str] = Query(None),
    primer_nombre: Optional[str] = Query(None),
    segundo_nombre: Optional[str] = Query(None),
    primer_apellido: Optional[str] = Query(None),
    segundo_apellido: Optional[str] = Query(None),
    sexo: Optional[str] = Query(None),
    estado: Optional[str] = Query(None),
    fecha_nac: Optional[str] = Query(None, description="YYYY-MM-DD"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    """Búsqueda paginada compartida por Pacientes y Recepción/Consultas."""
    filters = {k: v for k, v in {
        "q": q, "id": id, "cui": cui, "expediente": expediente,
        "documento": documento, "nombre": nombre,
        "primer_nombre": primer_nombre, "segundo_nombre": segundo_nombre,
        "primer_apellido": primer_apellido, "segundo_apellido": segundo_apellido,
        "sexo": sexo, "estado": estado, "fecha_nac": fecha_nac,
    }.items() if v is not None}
    return buscar_pacientes(db, filters, skip, limit)


@router.get("/neonatales", response_model=PacienteListResponse)
def listar_neonatales(
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    id_paciente: Optional[int] = Query(None),
    expediente: Optional[str] = Query(None),
    expediente_madre: Optional[str] = Query(None),
    fecha_nacimiento: Optional[str] = Query(None, description="YYYY-MM-DD"),
    nombre: Optional[str] = Query(None),
    sexo: Optional[str] = Query(None),
    estado: Optional[str] = Query(None),
):
    filters = {k: v for k, v in {
        "id_paciente": id_paciente, "expediente": expediente,
        "expediente_madre": expediente_madre,
        "fecha_nacimiento": fecha_nacimiento, "nombre": nombre,
        "sexo": sexo, "estado": estado,
    }.items() if v is not None}
    resultado = buscar_neonatales(db, filters, skip, limit)
    return resultado


@router.get("/personal-hospital", response_model=PacienteListResponse)
def listar_personal_hospital(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    expediente: Optional[str] = Query(None, description="Filtrar por expediente"),
    cui: Optional[str] = Query(None, description="Filtrar por CUI"),
    primer_nombre: Optional[str] = Query(None, description="Filtrar por primer nombre"),
    segundo_nombre: Optional[str] = Query(None, description="Filtrar por segundo nombre"),
    primer_apellido: Optional[str] = Query(None, description="Filtrar por primer apellido"),
    segundo_apellido: Optional[str] = Query(None, description="Filtrar por segundo apellido"),
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    filters = {k: v for k, v in {
        "expediente": expediente, "cui": cui,
        "primer_nombre": primer_nombre, "segundo_nombre": segundo_nombre,
        "primer_apellido": primer_apellido, "segundo_apellido": segundo_apellido,
    }.items() if v is not None}
    resultado = buscar_personal_hospital(db, filters, skip, limit)
    return resultado


@router.get("/con-consultas-recientes", response_model=PacienteListResponse)
def pacientes_con_consultas_recientes(
    q: Optional[str] = Query(None, description="Búsqueda por nombre o expediente"),
    expediente_desde: Optional[str] = Query(None, description="Inicio de rango de expediente"),
    expediente_hasta: Optional[str] = Query(None, description="Fin de rango de expediente"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    return buscar_pacientes_con_consultas_recientes(db, q, skip, limit, expediente_desde, expediente_hasta)


@router.get("/sin-consultas-recientes", response_model=PacienteListResponse)
def pacientes_sin_consultas_recientes(
    q: Optional[str] = Query(None, description="Búsqueda por nombre o expediente"),
    expediente_desde: Optional[str] = Query(None, description="Inicio de rango de expediente"),
    expediente_hasta: Optional[str] = Query(None, description="Fin de rango de expediente"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    return buscar_pacientes_sin_consultas_recientes(db, q, skip, limit, expediente_desde, expediente_hasta)


@router.post("/", response_model=PacienteOut, status_code=201)
def crear_paciente_endpoint(
    paciente_in: PacienteCreate,
    auto_expediente: bool = Query(False, description="Generar expediente automáticamente"),
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    return crear_paciente(db, paciente_in, auto_expediente, current_user.username)


@router.patch("/{paciente_id:int}", response_model=PacienteOut | dict)
def gestionar_paciente(
    paciente_id: int,
    paciente_update: Optional[PacienteUpdate] = None,
    accion: str = Query(
        default="mantener",
        pattern="^(mantener|generar|sobrescribir|activar|desactivar)$",
        description="Acción a ejecutar sobre el paciente"
    ),
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    """Aplica cambios o acciones de expediente; metadatos se gestionan internamente."""
    paciente = db.get(PacienteModel, paciente_id)
    if not paciente:
        raise HTTPException(status_code=404, detail=f"Paciente con ID {paciente_id} no encontrado")

    if accion == "activar":
        if paciente.estado == "A":
            raise HTTPException(status_code=400, detail="El paciente ya está activo")
        paciente.estado = "A"
        agregar_evento(paciente, usuario=current_user.username, accion="ACTIVADO")
        db.commit()
        db.refresh(paciente)
        return {"message": "Paciente activado exitosamente", "paciente_id": paciente_id, "estado": paciente.estado}

    if accion == "desactivar":
        if paciente.estado == "I":
            raise HTTPException(status_code=400, detail="El paciente ya está inactivo")
        paciente.estado = "I"
        agregar_evento(paciente, usuario=current_user.username, accion="DESACTIVADO")
        db.commit()
        db.refresh(paciente)
        return {"message": "Paciente desactivado exitosamente", "paciente_id": paciente_id, "estado": paciente.estado}

    if not paciente_update:
        raise HTTPException(status_code=400, detail="Se requieren datos para actualizar el paciente")

    try:
        datos_update = paciente_update.model_dump(exclude_unset=True)
        expediente_anterior = paciente.expediente
        expediente_generado = False

        if accion == "generar":
            if not paciente.expediente or paciente.expediente.strip() == "":
                datos_update["expediente"] = generar_expediente(db)
                expediente_generado = True
            else:
                datos_update.pop("expediente", None)
        elif accion == "sobrescribir":
            datos_update["expediente"] = generar_expediente(db)
            expediente_generado = True
        elif accion == "mantener":
            datos_update.pop("expediente", None)

        datos_update.pop("metadatos", None)

        fecha_nacimiento = datos_update.get("fecha_nacimiento", paciente.fecha_nacimiento)
        datos_extra = datos_update.get("datos_extra")
        if datos_extra is not None and paciente.datos_extra:
            datos_extra = {**paciente.datos_extra, **datos_extra}
        elif datos_extra is None:
            datos_extra = paciente.datos_extra
        validar_estudiante_publico(
            fecha_nacimiento,
            es_estudiante_publico_en_datos_extra(datos_extra),
        )

        cambio_a_fallecido = (
            "estado" in datos_update
            and datos_update["estado"] == "F"
            and paciente.estado != "F"
        )
        cambio_desde_fallecido = (
            "estado" in datos_update
            and datos_update["estado"] != "F"
            and paciente.estado == "F"
        )

        for key, value in datos_update.items():
            if key == "datos_extra" and paciente.datos_extra:
                paciente.datos_extra = {**paciente.datos_extra, **value}
            else:
                setattr(paciente, key, value)

        agregar_evento(
            paciente,
            usuario=current_user.username,
            accion="ACTUALIZADO",
            expediente_duplicado=(expediente_generado and expediente_anterior is not None)
        )

        db.commit()
        db.refresh(paciente)

        if "datos_extra" in datos_update:
            neonatales = (paciente.datos_extra or {}).get("neonatales") or {}
            nuevo_id_medico = neonatales.get("id_medico")
            if nuevo_id_medico is not None:
                constancia = db.query(ConstanciaNacimientoModel).filter(
                    ConstanciaNacimientoModel.paciente_id == paciente.id
                ).first()
                if constancia and constancia.personal_atencion_id != nuevo_id_medico:
                    constancia.personal_atencion_id = nuevo_id_medico
                    db.commit()

        if cambio_a_fallecido:
            try:
                actualizar_estado_por_paciente(paciente.id, "F", db)
            except Exception:
                pass
        elif cambio_desde_fallecido:
            try:
                actualizar_estado_por_paciente(paciente.id, "V", db)
            except Exception:
                pass

        normalizar_metadatos(paciente)
        return paciente

    except IntegrityError as e:
        db.rollback()
        error_msg = str(e.orig).lower() if hasattr(e, "orig") else str(e).lower()
        if "cui" in error_msg:
            raise HTTPException(status_code=400, detail="Ya existe un paciente con ese CUI")
        elif "expediente" in error_msg:
            raise HTTPException(status_code=400, detail="Ya existe un paciente con ese expediente")
        else:
            raise HTTPException(status_code=400, detail="Datos duplicados o inválidos")


@router.patch("/{paciente_id:int}/limpiar-cui", response_model=PacienteOut)
def limpiar_cui(
    paciente_id: int,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    paciente = db.get(PacienteModel, paciente_id)
    if not paciente:
        raise HTTPException(status_code=404, detail=f"Paciente con ID {paciente_id} no encontrado")
    paciente.cui = None
    agregar_evento(paciente, usuario=current_user.username, accion="ACTUALIZADO", detalle="CUI limpiado")
    db.commit()
    db.refresh(paciente)
    return paciente


@router.delete("/{paciente_id:int}/eliminar-permanente", status_code=204)
def eliminar_paciente_permanente(
    paciente_id: int,
    confirmacion: str = Query(..., description="Escribe 'CONFIRMAR' para eliminar permanentemente"),
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    """Exige rol administrador y confirmación literal antes del borrado físico."""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Solo administradores pueden eliminar permanentemente")
    if confirmacion != "CONFIRMAR":
        raise HTTPException(status_code=400, detail="Debe escribir 'CONFIRMAR' para eliminar permanentemente")

    paciente = db.get(PacienteModel, paciente_id)
    if not paciente:
        raise HTTPException(status_code=404, detail=f"Paciente con ID {paciente_id} no encontrado")

    db.delete(paciente)
    db.commit()
    return None


@router.get("/ultimos", response_model=PacienteListResponse)
def ultimos_pacientes(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    return obtener_ultimos_pacientes(db, limit, skip)


@router.get("/debug/count")
def debug_count(
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_admin_user)
):
    total = db.query(PacienteModel).count()
    activos = db.query(PacienteModel).filter(PacienteModel.estado == "A").count()
    inactivos = db.query(PacienteModel).filter(PacienteModel.estado == "I").count()
    ejemplos = db.query(PacienteModel).limit(3).all()
    return {
        "total": total,
        "activos": activos,
        "inactivos": inactivos,
        "ejemplos": [
            {
                "id": p.id,
                "expediente": p.expediente,
                "cui": p.cui,
                "nombre_completo": p.nombre_completo,
                "estado": p.estado
            }
            for p in ejemplos
        ]
    }


@router.get("/expediente/{expediente}", response_model=PacienteContacto)
def expediente_endpoint(
    expediente: str,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    paciente = db.query(PacienteModel).filter(
        PacienteModel.expediente == expediente
    ).first()

    if not paciente:
        raise HTTPException(status_code=404, detail="Paciente no encontrado")

    registrar_acceso(db, current_user.username, "pacientes", f"/pacientes/expediente/{expediente}", registro_id=paciente.id)
    return paciente


@router.get("/{paciente_id:int}", response_model=PacienteOut)
def obtener_paciente_endpoint(
    paciente_id: int,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    """Detalle por ID; se registra después de todas las rutas estáticas."""
    resultado = obtener_paciente(db, paciente_id)
    registrar_acceso(db, current_user.username, "pacientes", f"/pacientes/{paciente_id}", registro_id=paciente_id)
    return resultado
