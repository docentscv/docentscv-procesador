import os, psycopg2
con = psycopg2.connect(os.environ['DATABASE_URL']); con.autocommit = True; cur = con.cursor()

SQL = r"""
DROP FUNCTION public.admin_usuarios();
CREATE FUNCTION public.admin_usuarios()
 RETURNS TABLE(email text, nombre text, alta timestamp with time zone, ultimo_acceso timestamp with time zone, estado text, prueba_inicio date, pagado_hasta date, pagado_el timestamp with time zone, origen text, confirmado boolean, esp_maestros text[], esp_profesor text[], bolsas_listas text[], tg_vinculado boolean, tg_activo boolean)
 LANGUAGE plpgsql
 STABLE SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare dias int := coalesce((select valor from config where clave = 'dias_prueba'), '7')::int;
begin
  if auth.uid() is null or not exists (select 1 from admins where user_id = auth.uid()) then raise exception 'no_autorizado'; end if;
  return query
  select u.email::text, p.nombre, u.created_at, u.last_sign_in_at,
         case when d.user_id is null then 'sin_identificar'
              when a.pagado_hasta is not null and a.pagado_hasta >= current_date then 'pagado'
              when a.pagado_hasta is not null then 'pago_caducado'
              when a.prueba_inicio is not null and current_date - a.prueba_inicio < dias then 'en_prueba'
              when a.prueba_inicio is not null then 'prueba_terminada'
              else 'registrado' end,
         a.prueba_inicio, a.pagado_hasta,
         case when a.pagado_hasta is not null then coalesce(a.pagado_el, a.actualizado) end,
         a.origen,
         u.email_confirmed_at is not null,
         coalesce(pf.esp_maestros, '{}'), coalesce(pf.esp_profesor, '{}'),
         coalesce((select array_agg(distinct l.bolsa order by l.bolsa) from posiciones po join listas l on l.id = po.lista_id
                   where po.persona_id = d.persona_id and l.cuerpo <> 'maestros'), '{}'),
         tv.chat_id is not null,
         coalesce(tv.activo, false)
  from auth.users u
  left join identidades d on d.user_id = u.id
  left join personas p on p.id = d.persona_id
  left join accesos a on a.user_id = u.id
  left join perfiles pf on pf.id = u.id
  left join telegram_vinculos tv on tv.user_id = u.id
  where not exists (select 1 from admins x where x.user_id = u.id)
  order by u.created_at desc;
end $function$
"""

cur.execute(SQL)
print("admin_usuarios actualizada: añadidos tg_vinculado y tg_activo")

cur.execute("select pg_get_functiondef(oid) from pg_proc where proname = 'admin_usuarios' and pronamespace = 'public'::regnamespace")
print(cur.fetchone()[0])
