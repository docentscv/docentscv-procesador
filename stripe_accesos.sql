-- DocentsCV · Pago por Stripe en la web (y por tanto también disponible en iPhone, vía la web).
-- No toca el pago por Google Play Billing dentro de la app Android: eso sigue exactamente igual.
--
-- `accesos` no cambia (user_id, prueba_inicio, pagado_hasta, origen, actualizado, pagado_el,
-- descuento_avisado): el webhook de Stripe simplemente hace el mismo upsert que ya hace
-- admin_dar_acceso() para los regalos, pero con origen='stripe' en vez de 'regalo'.
--
-- Esta tabla es solo para que el webhook sea idempotente: Stripe puede reenviar el mismo evento
-- más de una vez (reintentos), y con esto el segundo intento no vuelve a procesarse.
-- Ejecutado ya en Supabase (2026-12-15), vía el patrón habitual de diagnóstico+workflow.

create table if not exists stripe_eventos (
  id text primary key,
  procesado_el timestamptz not null default now()
);

-- Solo lo usa el webhook, que entra con la service role key (salta RLS). No hace falta política.
alter table stripe_eventos enable row level security;
