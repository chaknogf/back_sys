"""Router aislado para el consumidor Kardexa.

Expone el mismo contrato funcional bajo un prefijo propio (`/kardexa/insumos`)
para que Kardexa pueda evolucionar/validarse (p. ej. auditoría) sin obligar a
cambiar el prefijo histórico `/insumos` usado por otros clientes.

Importante: este router solo monta/adapta HTTP; la lógica vive en los services
del módulo. Si Kardexa necesita nombres/rutas distintas, se deben definir aquí
( o en subrouters propios de este paquete) delegando a los mismos services,
sin duplicar reglas de negocio.
"""

from fastapi import APIRouter

from modules.insumos.catalogo_router import router as catalogo_router
from modules.insumos.almacen_router import router as almacen_router
from modules.insumos.flujo_router import router as flujo_router
from modules.insumos.atencion_router import router as atencion_router

router = APIRouter(prefix="/kardexa/insumos")

# Mismo orden que el agregador histórico: el comodín /{insumo_id} del catálogo
# va al final para no interceptar rutas literales.
router.include_router(almacen_router)
router.include_router(flujo_router)
router.include_router(atencion_router)
router.include_router(catalogo_router)
