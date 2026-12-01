-- Rollback de 090: elimina únicamente el archivo de cajas.
-- No toca otras tablas: la nueva tabla no tiene FKs salientes.
BEGIN;

DROP TABLE IF EXISTS public.archivo_cajas;

COMMIT;
