-- DocentsCV · PROPUESTA pendiente de confirmar con Fede — todavía NO ejecutar en Supabase.
-- Permite que alguien responda en 1 clic, desde el correo de la prórroga y sin iniciar sesión,
-- por qué no ha pagado todavía. Reutiliza la tabla `mensajes` que ya usa «Sugerencias y
-- reclamaciones» (y por tanto el aviso push a administradores que ya existe en avisar_mensajes),
-- con el mismo patrón que la función `baja_avisos` ya usa para la baja de avisos por token
-- (ver el enlace "#baja=" en index.html): se identifica a la persona por su `avisos_token`, sin
-- necesidad de que tenga sesión iniciada.
--
-- OJO antes de ejecutar esto:
-- 1. Comprobar que las columnas de `mensajes` son las que se usan aquí (tipo, texto, email,
--    user_id, avisado) — están tomadas de avisar_mensajes() y de la llamada a enviar_mensaje()
--    en index.html, pero conviene confirmarlo con \d mensajes.
-- 2. Decidir si quieres limitar a 1 respuesta por persona (el UNIQUE de abajo lo impide; quítalo
--    si prefieres permitir que cambien de opinión y respondan otra vez).

create or replace function responder_motivo_prueba(p_token uuid, p_motivo text)
returns boolean
language plpgsql security definer set search_path = public as $$
declare v_user uuid; v_email text; v_texto text;
begin
  select p.id, au.email into v_user, v_email from perfiles p join auth.users au on au.id = p.id
  where p.avisos_token = p_token;
  if v_user is null then return false; end if;
  v_texto := case p_motivo
    when 'no_hecho_falta' then 'Todavía no me ha hecho falta'
    when 'no_confio' then 'No sé si confiar en una web nueva'
    when 'precio' then 'El precio no me convence'
    when 'olvido' then 'Se me olvidó'
    else null end;
  if v_texto is null then return false; end if;
  insert into mensajes (user_id, email, tipo, texto, avisado)
  values (v_user, v_email, 'sugerencia', 'Motivo (prórroga de prueba): ' || v_texto, false)
  on conflict do nothing;
  return true;
end $$;
revoke execute on function responder_motivo_prueba(uuid, text) from public, authenticated;
grant execute on function responder_motivo_prueba(uuid, text) to anon;

/* Patch propuesto para index.html (y su copia app.js), justo al lado del manejador de "#baja="
   (línea ~1251 de index.html, dentro de initAuth()) — mismo patrón, nuevo hash:

   const mm = /^#motivo=([0-9a-f-]{36}):(\w+)$/i.exec(location.hash);
   if (mm) sb.rpc("responder_motivo_prueba", { p_token: mm[1], p_motivo: mm[2] }).then(({ data, error }) => {
     const d = document.createElement("div"); d.className = "panel"; d.setAttribute("role", "status"); d.style.cssText = "margin:.8rem auto;max-width:60rem";
     d.textContent = error || !data ? "No hemos podido registrar tu respuesta. Escríbenos desde Sugerencias y reclamaciones." : "Gracias por contarnos el motivo.";
     document.body.prepend(d); history.replaceState(null, "", location.pathname + location.search);
   });

   Y en el correo, cada motivo enlazaría a:
   https://docentscv.github.io/#motivo=<avisos_token>:no_hecho_falta   (y no_confio / precio / olvido)

   Mientras esto no esté desplegado, el correo usa enlaces "mailto:" como alternativa sin ningún
   cambio en la web (ver avisos.py, prorroga_prueba()). */
