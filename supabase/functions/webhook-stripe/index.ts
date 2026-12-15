// Webhook de Stripe: cuando se completa un pago (Checkout), marca el acceso como pagado
// exactamente igual que admin_dar_acceso (misma tabla, mismas columnas), pero con origen='stripe'.
// Idempotente: cada evento de Stripe se procesa una sola vez (tabla stripe_eventos).
//
// Variables de entorno necesarias (Fede las configura con `supabase secrets set`):
//   STRIPE_SECRET_KEY          -> misma clave que en crear-sesion-stripe
//   STRIPE_WEBHOOK_SECRET      -> la "signing secret" que da Stripe al crear el endpoint (whsec_...)
// SUPABASE_URL y SUPABASE_SERVICE_ROLE_KEY ya los pone Supabase automáticamente.

import { createClient } from "https://esm.sh/@supabase/supabase-js@2";
import Stripe from "https://esm.sh/stripe@17.4.0?target=denonext";

const SUPABASE_URL = Deno.env.get("SUPABASE_URL")!;
const SERVICE_ROLE_KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
const STRIPE_SECRET_KEY = Deno.env.get("STRIPE_SECRET_KEY")!;
const STRIPE_WEBHOOK_SECRET = Deno.env.get("STRIPE_WEBHOOK_SECRET")!;

const stripe = new Stripe(STRIPE_SECRET_KEY, { apiVersion: "2024-12-18.acacia" });
const sbServicio = createClient(SUPABASE_URL, SERVICE_ROLE_KEY);

Deno.serve(async (req) => {
  if (req.method !== "POST") return new Response("metodo no permitido", { status: 405 });

  const firma = req.headers.get("Stripe-Signature");
  const cuerpo = await req.text();
  if (!firma) return new Response("falta firma", { status: 400 });

  let evento: Stripe.Event;
  try {
    evento = await stripe.webhooks.constructEventAsync(cuerpo, firma, STRIPE_WEBHOOK_SECRET);
  } catch (e) {
    console.error("firma invalida", e);
    return new Response("firma invalida", { status: 400 });
  }

  // Idempotencia: si ya procesamos este evento, no repetir el efecto.
  const { error: dupError } = await sbServicio.from("stripe_eventos").insert({ id: evento.id });
  if (dupError) {
    // conflicto de clave primaria = ya estaba procesado; cualquier otro error, lo devolvemos para que Stripe reintente
    if (dupError.code === "23505") return new Response("ya procesado", { status: 200 });
    console.error("error guardando stripe_eventos", dupError);
    return new Response("error_interno", { status: 500 });
  }

  try {
    if (evento.type === "checkout.session.completed" || evento.type === "checkout.session.async_payment_succeeded") {
      const session = evento.data.object as Stripe.Checkout.Session;
      if (session.payment_status === "paid") {
        await marcarPagado(session);
      }
    }
  } catch (e) {
    console.error("error procesando evento", evento.type, e);
    return new Response("error_interno", { status: 500 });
  }

  return new Response("ok", { status: 200 });
});

async function marcarPagado(session: Stripe.Checkout.Session) {
  const userId = session.metadata?.user_id;
  if (!userId) { console.error("sesion sin user_id en metadata", session.id); return; }

  const { data: cfg } = await sbServicio.from("config").select("valor").eq("clave", "fin_curso").maybeSingle();
  const finCurso = session.metadata?.fin_curso || cfg?.valor || "2027-06-30";

  const { error } = await sbServicio.from("accesos").upsert({
    user_id: userId,
    pagado_hasta: finCurso,
    pagado_el: new Date().toISOString(),
    origen: "stripe",
    actualizado: new Date().toISOString(),
  }, { onConflict: "user_id" });

  if (error) console.error("error marcando accesos pagado", userId, error);
}
