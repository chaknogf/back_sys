-- 090: archivo de cajas etiquetadas (QR + Code128).
--
-- Crea `archivo_cajas` con:
--   * `codigo`: correlativo estable CAJA-YYYY-NNNNNN usado por el Code128.
--   * `token_publico`: token opaco usado por la URL pública del QR.
--   * `titulo`/`contenido`: texto editable sin afectar los códigos.
--
-- Reversible: migrations/rollback/090_archivo_cajas_rollback.sql
-- Idempotente (IF NOT EXISTS).

BEGIN;

CREATE TABLE IF NOT EXISTS public.archivo_cajas (
    id             SERIAL PRIMARY KEY,
    codigo         VARCHAR(32)  NOT NULL,
    token_publico  VARCHAR(64)  NOT NULL,
    titulo         VARCHAR(120) NOT NULL,
    contenido      TEXT         NOT NULL,
    activo         BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at     TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at     TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CONSTRAINT uq_archivo_cajas_codigo UNIQUE (codigo),
    CONSTRAINT uq_archivo_cajas_token_publico UNIQUE (token_publico),
    CONSTRAINT chk_archivo_cajas_codigo CHECK (char_length(btrim(codigo)) BETWEEN 1 AND 32),
    CONSTRAINT chk_archivo_cajas_token_publico CHECK (char_length(btrim(token_publico)) BETWEEN 1 AND 64),
    CONSTRAINT chk_archivo_cajas_titulo CHECK (char_length(btrim(titulo)) BETWEEN 1 AND 120),
    CONSTRAINT chk_archivo_cajas_contenido CHECK (char_length(btrim(contenido)) >= 1)
);

CREATE INDEX IF NOT EXISTS ix_archivo_cajas_activo
    ON public.archivo_cajas (activo) WHERE activo;
CREATE INDEX IF NOT EXISTS ix_archivo_cajas_created_at
    ON public.archivo_cajas (created_at DESC);

COMMIT;
