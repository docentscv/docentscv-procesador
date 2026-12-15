// Crea una sesión de Stripe Checkout para el pago único del curso (web / iPhone).
// No toca nada del pago por Google Play (eso sigue igual, por Play Billing, dentro de la app Android).
//
// Variables de entorno necesarias (Fede las configura con `supabase secrets set`):
//   STRIPE_SECRET_KEY   -> clave secreta de Stripe (sk_live_... o sk_test_...)
//   SITE_URL            -> opcional, por defecto "https://docentscv.github.io"
// SUPABASE_URL, SUPABASE_ANON_KEY y SUPABASE_SERVICE_ROLE_KEY ya los pone Supabase automáticamente.

import { createClient } from "https://esm.sh/@supabase/supabase-js@2";
import Stripe from "https://esm.sh/stripe@17.4.0?target=denonext";

const SUPABASE_URL = Deno.env.get("SUPABASE_URL")!;
const SUPABASE_ANON_KEY = Deno.env.get("SUPABASE_ANON_KEY")!;
const STRIPE_SECRET_KEY = Deno.env.get("STRIPE_SECRET_KEY")!;
const SITE_URL = Deno.env.get("SITE_URL") || "https://docentscv.github.io";

const stripe = new Stripe(STRIPE_SECRET_KEY, { apiVersion: "2024-12-18.acacia" });

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { headers: CORS });
  if (req.method !== "POST") return json({ ok: false, error: "metodo_no_permitido" }, 405);

  const auth = req.headers.get("Authorization") || "";
  if (!auth.startsWith("Bearer ")) return json({ ok: false, error: "no_autenticado" }, 401);

  // Cliente "como el usuario" (respeta RLS) para saber quién es y qué precio le toca.
  const sbUsuario = createClient(SUPABASE_URL, SUPABASE_ANON_KEY, {
    global: { headers: { Authorization: auth } },
  });

  const { data: userData, error: userErr } = await sbUsuario.auth.getUser();
  if (userErr || !userData?.user) return json({ ok: false, error: "no_autenticado" }, 401);
  const user = userData.user;

  const { data: acceso, error: accErr } = await sbUsuario.rpc("mi_acceso");
  if (accErr || !acceso) return json({ ok: false, error: "no_se_pudo_comprobar_acceso" }, 500);
  if (!acceso.cobro_activo) return json({ ok: false, error: "cobro_no_activo" }, 400);
  if (acceso.activo && !acceso.en_prueba) return json({ ok: false, error: "ya_tienes_acceso" }, 400);

  const precio = Number(acceso.precio ?? "9.99");
  const finCurso = acceso.fin_curso || null;
  if (!Number.isFinite(precio) || precio <= 0) return json({ ok: false, error: "precio_invalido" }, 500);

  try {
    const session = await stripe.checkout.sessions.create({
      mode: "payment",
      payment_method_types: ["card"],
      customer_email: user.email ?? undefined,
      line_items: [{
        price_data: {
          currency: "eur",
          unit_amount: Math.round(precio * 100),
          product_data: { name: "DocentsCV · acceso a todo el curso" },
        },
        quantity: 1,
      }],
      metadata: { user_id: user.id, fin_curso: finCurso ?? "" },
      success_url: `${SITE_URL}/#pago-ok`,
      cancel_url: `${SITE_URL}/#pago-cancelado`,
    });
    return json({ ok: true, url: session.url });
  } catch (e) {
    console.error("crear-sesion-stripe", e);
    return json({ ok: false, error: "error_stripe" }, 500);
  }
});

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { ...CORS, "Content-Type": "application/json" },
  });
}
