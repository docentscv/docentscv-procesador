"""Avisos por email (Brevo) cuando se cargan las plazas ofertadas de un día.
Se envía como mucho MAXIMO emails por ejecución (el plan gratuito de Brevo permite 300 al día);
quien no llegue recibirá el aviso en la siguiente ejecución (cada 15 min)."""
import os, re, json, html, base64, urllib.request, urllib.error, urllib.parse, datetime

WEB = 'https://docentscv.github.io/'
MAXIMO = 250

def fmt(f): return '/'.join(reversed(f.split('-')))

def construir(fecha, token, filas):
    tot = sum(r['n'] for r in filas)
    asunto = f'{tot} plaza{"s" if tot != 1 else ""} ofertada{"s" if tot != 1 else ""} en tus bolsas · adjudicación del {fmt(fecha)}'
    baja = f'{WEB}#baja={token}'
    h, t = [], []
    for r in filas:
        cen = r['centros'] or []
        lista = ''.join(f'<li>{html.escape(c)}</li>' for c in cen[:8]) + (f'<li>… y {len(cen) - 8} centros más</li>' if len(cen) > 8 else '')
        h.append(f'<p style="margin:16px 0 4px"><b>{html.escape(r["especialidad"])}</b> — {r["n"]} plaza{"s" if r["n"] != 1 else ""} ({r["nv"]} vacante{"s" if r["nv"] != 1 else ""})</p><ul style="margin:0 0 0 18px;padding:0">{lista}</ul>')
        t.append(f'{r["especialidad"]}: {r["n"]} plaza{"s" if r["n"] != 1 else ""} ({r["nv"]} vacante{"s" if r["nv"] != 1 else ""})\n' + '\n'.join('  - ' + c for c in cen[:8]) + (f'\n  … y {len(cen) - 8} centros más' if len(cen) > 8 else ''))
    cuerpo_h = (f'<div style="font-family:Arial,sans-serif;font-size:15px;color:#1a2433;max-width:560px">'
                f'<h2 style="margin:0 0 8px">Plazas ofertadas el {fmt(fecha)}</h2>'
                f'<p style="margin:0">La Conselleria ha publicado las plazas que se adjudicarán ese día. Estas son las de tus bolsas:</p>{"".join(h)}'
                f'<p style="margin:20px 0 6px"><a href="{WEB}" style="background:#0F7B8A;color:#fff;padding:10px 16px;border-radius:8px;text-decoration:none;display:inline-block">Ver mis oportunidades</a></p>'
                f'<p style="font-size:12px;color:#667;margin-top:24px">Recibes este aviso porque lo tienes activado en Mi apartado de DocentsCV. <a href="{baja}">Dejar de recibir avisos</a>.</p></div>')
    cuerpo_t = (f'Plazas ofertadas el {fmt(fecha)}\n\nLa Conselleria ha publicado las plazas que se adjudicarán ese día. Estas son las de tus bolsas:\n\n' + '\n\n'.join(t) +
                f'\n\nVer mis oportunidades: {WEB}\n\nPara dejar de recibir avisos: {baja}\n')
    return asunto, cuerpo_h, cuerpo_t, baja

def enviar(api_key, remitente, destino, asunto, cuerpo_h, cuerpo_t, baja):
    datos = {'sender': {'name': 'DocentsCV', 'email': remitente}, 'to': [{'email': destino}], 'subject': asunto,
             'htmlContent': cuerpo_h, 'textContent': cuerpo_t}
    if baja: datos['headers'] = {'List-Unsubscribe': f'<{baja}>'}
    rq = urllib.request.Request('https://api.brevo.com/v3/smtp/email', data=json.dumps(datos).encode(),
                                headers={'api-key': api_key, 'content-type': 'application/json', 'accept': 'application/json'})
    with urllib.request.urlopen(rq, timeout=30) as r: return r.status

def avisar_ofertas(psql, lit, fecha, enviar_fn=enviar):
    clave = os.environ.get('BREVO_API_KEY', '').strip().strip('"\'')
    if not clave: print('avisos: falta el secreto BREVO_API_KEY; no se envía nada'); return 0
    if fecha < (datetime.date.today() - datetime.timedelta(days=1)).isoformat(): print('avisos: oferta antigua, no se avisa'); return 0
    remitente = os.environ.get('BREVO_SENDER', '').strip() or 'docentscv@gmail.com'
    txt = psql(f"select coalesce(jsonb_agg(t), '[]'::jsonb) from avisos_ofertas_pendientes({lit(fecha)}) t", tuples=True).strip()
    por = {}
    for r in json.loads(txt or '[]'): por.setdefault(r['user_id'], []).append(r)
    enviados = 0
    for uid, filas in list(por.items())[:MAXIMO]:
        asunto, ch, ct, baja = construir(fecha, filas[0]['token'], filas)
        try: enviar_fn(clave, remitente, filas[0]['email'], asunto, ch, ct, baja)
        except urllib.error.HTTPError as e:
            print('avisos: error de Brevo', e.code, e.read().decode()[:200]); break
        except Exception as e: print('avisos: error', repr(e)[:200]); break
        psql(f"update perfiles set avisos_fecha = {lit(fecha)} where id = {lit(uid)}"); enviados += 1
    print(f'avisos: {enviados} enviado(s), {max(len(por) - enviados, 0)} pendiente(s)')
    return enviados


# ---------- notificaciones push ----------
def asegurar_vapid(psql, lit):
    """Crea (una sola vez) el par de claves de las notificaciones push y lo guarda en la tabla config."""
    ya = psql("select count(*) from config where clave in ('vapid_publica', 'vapid_privada')", tuples=True).strip()
    if ya == '2': return False
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives import serialization as ser
    k = ec.generate_private_key(ec.SECP256R1())
    pem = k.private_bytes(ser.Encoding.PEM, ser.PrivateFormat.PKCS8, ser.NoEncryption()).decode()
    pub = base64.urlsafe_b64encode(k.public_key().public_bytes(ser.Encoding.X962, ser.PublicFormat.UncompressedPoint)).rstrip(b'=').decode()
    psql(f"insert into config(clave, valor) values ('vapid_publica', {lit(pub)}), ('vapid_privada', {lit(pem)}) on conflict (clave) do nothing")
    print('push: claves VAPID creadas')
    return True

def _vapid(clave_pem):
    """Clave privada de las notificaciones. psql devuelve el PEM con una línea en blanco al final, y eso hacía fallar a
    Vapid.from_pem («Could not deserialize key data»): por eso se recorta, y si aun así falla se construye desde el valor numérico."""
    from py_vapid import Vapid
    pem = clave_pem.strip()
    try: return Vapid.from_pem(pem.encode())
    except Exception:
        from cryptography.hazmat.primitives import serialization as ser
        k = ser.load_pem_private_key(pem.encode(), password=None)
        return Vapid.from_raw(base64.urlsafe_b64encode(k.private_numbers().private_value.to_bytes(32, 'big')).rstrip(b'='))

def enviar_push(clave_pem, sub, carga, remitente):
    from pywebpush import webpush
    webpush(subscription_info=sub, data=json.dumps(carga), vapid_private_key=_vapid(clave_pem),
            vapid_claims={'sub': 'mailto:' + remitente}, ttl=60 * 60 * 24)

def avisar_push(psql, lit, fecha, enviar_fn=None):
    if fecha < (datetime.date.today() - datetime.timedelta(days=1)).isoformat(): print('push: oferta antigua, no se avisa'); return 0
    remitente = os.environ.get('BREVO_SENDER', '').strip() or 'docentscv@gmail.com'
    if enviar_fn is None:
        pem = psql("select valor from config where clave = 'vapid_privada'", tuples=True)
        if not pem.strip(): print('push: aún no hay claves'); return 0
        enviar_fn = lambda sub, carga: enviar_push(pem, sub, carga, remitente)
    txt = psql(f"select coalesce(jsonb_agg(t), '[]'::jsonb) from push_ofertas_pendientes({lit(fecha)}) t", tuples=True).strip()
    filas = json.loads(txt or '[]'); usuarios, quitar = {}, []
    for r in filas: usuarios.setdefault(r['user_id'], []).append(r)
    ok = 0
    for uid, subs in usuarios.items():
        r0 = subs[0]
        carga = {'title': f'📢 Nuevas plazas ofertadas · {fmt(fecha)}',
                 'body': f'{r0["n"]} plaza{"s" if r0["n"] != 1 else ""} en tus bolsas ({r0["nv"]} vacante{"s" if r0["nv"] != 1 else ""}). ¡No lo dejes pasar! Toca para ver tu mejor oportunidad.',
                 'url': '/', 'tag': 'ofertas-' + fecha}
        enviado = False
        for s in subs:
            try:
                enviar_fn({'endpoint': s['endpoint'], 'keys': {'p256dh': s['p256dh'], 'auth': s['auth']}}, carga); enviado = True
            except Exception as e:
                cod = getattr(getattr(e, 'response', None), 'status_code', None)
                if cod in (404, 410): quitar.append(s['endpoint'])       # el dispositivo ya no existe
                else: print('push: error', cod, repr(e)[:120])
        if enviado:
            psql(f"update perfiles set push_fecha = {lit(fecha)} where id = {lit(uid)}"); ok += 1
    for ep in quitar: psql(f"delete from push_suscripciones where endpoint = {lit(ep)}")
    print(f'push: {ok} usuario(s) avisado(s), {len(quitar)} dispositivo(s) retirado(s)')
    return ok


def descripcion(nombre, tipo=None):
    """Texto claro de qué datos son, a partir del nombre del PDF de la Conselleria (p. ej. 261030_pue_def.pdf)."""
    n = (nombre or '').lower(); m = re.match(r'^(\d{2})(\d{2})(\d{2})_', n); f = f' ({m.group(3)}/{m.group(2)})' if m else ''
    if tipo == 'continua' or '_lis_' in n: return 'Adjudicación continua de ' + ('Maestros' if '_lis_mae' in n else 'Secundaria y otros cuerpos') + f
    if tipo == 'dificil_adj' or n.endswith('_par.pdf'): return 'Adjudicaciones de difícil cobertura' + f
    if tipo == 'dificil': return 'Plazas de difícil cobertura' + f
    if tipo == 'ofertas' or '_pue_' in n: return 'Plazas ofertadas' + f
    if tipo == 'inicio_curso': return 'Listas de inicio de curso'
    return nombre

def avisar_admin(psql, lit, resultados, enviar_fn=None, titulo=None, icono=None):
    """Una notificación para los administradores con el resultado de las cargas de esta ejecución.
    resultados: lista de (nombre, True/False, detalle)."""
    if not resultados: return 0
    remitente = os.environ.get('BREVO_SENDER', '').strip() or 'docentscv@gmail.com'
    if enviar_fn is None:
        pem = psql("select valor from config where clave = 'vapid_privada'", tuples=True)
        if not pem.strip(): return 0
        enviar_fn = lambda sub, carga: enviar_push(pem, sub, carga, remitente)
    bien = [r for r in resultados if r[1]]; mal = [r for r in resultados if not r[1]]
    if titulo is None and icono is None:      # carga normal de PDF: mensaje claro y cercano
        titulo = '📢 Nuevos datos subidos a DocentsCV' if not mal else ('⚠️ Carga con errores en DocentsCV' if bien else '❌ Error al cargar datos en DocentsCV')
        lineas = ['• ' + descripcion(r[0], r[3] if len(r) > 3 else None) for r in bien]
        lineas += [f'❌ {r[0]}' + (f' · {str(r[2]).splitlines()[0][:70]}' if r[2] else '') for r in mal]
        if not mal: lineas.append('¡No lo dejes pasar! 👀')
    else:
        lineas = [f'{icono if icono is not None else ("✅" if r[1] else "❌")} {r[0]}' + (f' · {str(r[2]).splitlines()[0][:60]}' if r[2] else '') for r in resultados]
    carga = {'title': titulo, 'body': '\n'.join(lineas)[:300], 'url': '/', 'tag': 'admin-' + (icono and 'msg' or 'carga')}
    filas = json.loads(psql("select coalesce(jsonb_agg(t), '[]'::jsonb) from (select s.endpoint, s.p256dh, s.auth from push_suscripciones s join admins a on a.user_id = s.user_id) t", tuples=True).strip() or '[]')
    ok, quitar = 0, []
    for s in filas:
        try: enviar_fn({'endpoint': s['endpoint'], 'keys': {'p256dh': s['p256dh'], 'auth': s['auth']}}, carga); ok += 1
        except Exception as e:
            cod = getattr(getattr(e, 'response', None), 'status_code', None)
            if cod in (404, 410): quitar.append(s['endpoint'])
            else: print('push admin: error', cod, repr(e)[:120])
    for ep in quitar: psql(f"delete from push_suscripciones where endpoint = {lit(ep)}")
    print(f'push admin: {ok} dispositivo(s) avisado(s)')
    return ok


def avisar_fav(psql, lit, tipo, fecha, enviar_fn=None):
    """Aviso push a quien tiene centros favoritos con plazas nuevas (tipo: 'ofertas' o 'dificil')."""
    if fecha < (datetime.date.today() - datetime.timedelta(days=1)).isoformat(): print('push fav: publicación antigua, no se avisa'); return 0
    remitente = os.environ.get('BREVO_SENDER', '').strip() or 'docentscv@gmail.com'
    if enviar_fn is None:
        pem = psql("select valor from config where clave = 'vapid_privada'", tuples=True)
        if not pem.strip(): print('push fav: aún no hay claves'); return 0
        enviar_fn = lambda sub, carga: enviar_push(pem, sub, carga, remitente)
    txt = psql(f"select coalesce(jsonb_agg(t), '[]'::jsonb) from push_fav_pendientes({lit(tipo)}, {lit(fecha)}) t", tuples=True).strip()
    usuarios, quitar, ok = {}, [], 0
    for r in json.loads(txt or '[]'): usuarios.setdefault(r['user_id'], []).append(r)
    for uid, subs in usuarios.items():
        r0 = subs[0]; cen = r0['centros'] or []
        donde = ', '.join(cen[:2]) + (f' y {len(cen) - 2} más' if len(cen) > 2 else '')
        que = 'ofertadas' if tipo == 'ofertas' else 'de difícil cobertura'
        carga = {'title': f'⭐ Plazas {que} en tus centros favoritos',
                 'body': f'{r0["n"]} plaza{"s" if r0["n"] != 1 else ""} en {donde}. ¡No lo dejes pasar!', 'url': '/', 'tag': f'fav-{tipo}-{fecha}'}
        enviado = False
        for s in subs:
            try: enviar_fn({'endpoint': s['endpoint'], 'keys': {'p256dh': s['p256dh'], 'auth': s['auth']}}, carga); enviado = True
            except Exception as e:
                cod = getattr(getattr(e, 'response', None), 'status_code', None)
                if cod in (404, 410): quitar.append(s['endpoint'])
                else: print('push fav: error', cod, repr(e)[:120])
        if enviado:
            psql(f"insert into fav_avisos(user_id, tipo, fecha) values ({lit(uid)}, {lit(tipo)}, {lit(fecha)}) on conflict do nothing"); ok += 1
    for ep in quitar: psql(f"delete from push_suscripciones where endpoint = {lit(ep)}")
    print(f'push fav ({tipo}): {ok} usuario(s) avisado(s)')
    return ok


def avisar_mensajes(psql, lit, enviar_fn=None):
    """Avisa a los administradores (push) de los mensajes nuevos de sugerencias/reclamaciones."""
    txt = psql("select coalesce(jsonb_agg(t), '[]'::jsonb) from (select id, tipo, texto from mensajes where not avisado order by id limit 5) t", tuples=True).strip()
    filas = json.loads(txt or '[]')
    if not filas: return 0
    nombres = {'especialidad': 'Cambio de especialidad', 'sugerencia': 'Sugerencia', 'reclamacion': 'Reclamación', 'error': 'Error', 'otro': 'Mensaje'}
    res = [(nombres.get(f['tipo'], 'Mensaje'), True, ' '.join(f['texto'].split())[:70]) for f in filas]
    n = avisar_admin(psql, lit, res, enviar_fn=enviar_fn, titulo='💬 ' + (f'{len(filas)} mensajes nuevos' if len(filas) > 1 else 'Mensaje nuevo') + ' en DocentsCV', icono='•')
    psql("update mensajes set avisado = true where id in (" + ','.join(str(int(f['id'])) for f in filas) + ")")
    return n


def avisar_continua(psql, lit, fecha, grupo, enviar_fn=None):
    """Aviso push a quien sigue en la bolsa SIN plaza cuando se carga una adjudicación continua nueva (grupo: 'maestros' u 'otros').
    Todos reciben el mismo mensaje (también quien acaba de volver a estar disponible)."""
    if fecha < (datetime.date.today() - datetime.timedelta(days=2)).isoformat(): print('push continua: lista antigua, no se avisa'); return 0
    remitente = os.environ.get('BREVO_SENDER', '').strip() or 'docentscv@gmail.com'
    if enviar_fn is None:
        pem = psql("select valor from config where clave = 'vapid_privada'", tuples=True)
        if not pem.strip(): print('push continua: aún no hay claves'); return 0
        enviar_fn = lambda sub, carga: enviar_push(pem, sub, carga, remitente)
    txt = psql(f"select coalesce(jsonb_agg(t), '[]'::jsonb) from push_continua_pendientes({lit(fecha)}, {lit(grupo)}) t", tuples=True).strip()
    usuarios, quitar, ok = {}, [], 0
    for r in json.loads(txt or '[]'): usuarios.setdefault(r['user_id'], []).append(r)
    cuerpo = 'Maestros' if grupo == 'maestros' else 'Secundaria y otros cuerpos'
    for uid, subs in usuarios.items():
        r0 = subs[0]; bolsa = (r0['bolsa'] or '')[:40]
        donde = f'en {bolsa}' if r0['nlistas'] == 1 else f'en {r0["nlistas"]} bolsas (la mejor, {bolsa})'
        carga = {'title': f'📢 Nueva adjudicación continua · {cuerpo} · {fmt(fecha)}', 'body': f'Sigues sin plaza: vas el nº {r0["pos"]} {donde}. Mira si has subido y qué plazas hay. ¡No lo dejes pasar!', 'url': '/', 'tag': f'continua-{grupo}-{fecha}'}
        enviado = False
        for s in subs:
            try: enviar_fn({'endpoint': s['endpoint'], 'keys': {'p256dh': s['p256dh'], 'auth': s['auth']}}, carga); enviado = True
            except Exception as e:
                cod = getattr(getattr(e, 'response', None), 'status_code', None)
                if cod in (404, 410): quitar.append(s['endpoint'])
                else: print('push continua: error', cod, repr(e)[:120])
        if enviado:
            psql(f"insert into avisos_continua(user_id, fecha, grupo) values ({lit(uid)}, {lit(fecha)}, {lit(grupo)}) on conflict do nothing"); ok += 1
    for ep in quitar: psql(f"delete from push_suscripciones where endpoint = {lit(ep)}")
    print(f'push continua ({grupo}): {ok} usuario(s) avisado(s)')
    return ok


# ---------- avisos de adjudicación continua: «te han dado plaza» y «vuelves a estar en bolsa» ----------
def _txt_evento(r, fecha):
    """(titulo, cuerpo corto, asunto, titular del email, párrafo del email) según el tipo de aviso."""
    if r['tipo'] == 'plaza':
        donde = ' · '.join(x for x in [(r.get('centro') or '').strip(), (r.get('localidad') or '').strip().title()] if x)
        esp = (r.get('especialidad') or '').strip()
        corto = (donde + (f' · {esp}' if esp else '')) or f'Bolsa: {(r["bolsa"] or "")[:40]}'
        return ('🎉 ¡Te han dado plaza!', corto + '. Mira los detalles en DocentsCV.',
                f'🎉 Te han dado plaza · adjudicación continua del {fmt(fecha)}', '¡Te han dado plaza!',
                f'En la adjudicación continua del {fmt(fecha)} figura una plaza para ti ({corto}). Compruébalo en DocentsCV y en la web de la Conselleria: lo que vale es la resolución oficial.')
    return ('🔄 Vuelves a estar en bolsa', f'Ya no tienes plaza adjudicada y vuelves a la bolsa (nº {r["pos"]}). ¡No pierdas la oportunidad de conseguir nuevas plazas!',
            f'🔄 Vuelves a estar en bolsa · adjudicación continua del {fmt(fecha)}', 'Vuelves a estar en bolsa',
            f'En la adjudicación continua del {fmt(fecha)} ya no tienes plaza adjudicada y vuelves a estar disponible en la bolsa (nº {r["pos"]}). No pierdas la oportunidad de conseguir nuevas plazas: mira qué hay en DocentsCV.')


def avisar_eventos(psql, lit, fecha, grupo, enviar_mail=enviar, enviar_fn=None):
    """Dos avisos por email (si lo tiene activado) y por notificación (si la tiene activa), una sola vez por persona y lista:
    'plaza' = te han adjudicado plaza; 'vuelve' = tenías plaza y vuelves a estar en bolsa sin ella."""
    if fecha < (datetime.date.today() - datetime.timedelta(days=2)).isoformat(): print('eventos: lista antigua, no se avisa'); return 0
    clave = os.environ.get('BREVO_API_KEY', '').strip().strip('"\'')
    remitente = os.environ.get('BREVO_SENDER', '').strip() or 'docentscv@gmail.com'
    if enviar_fn is None:
        pem = psql("select valor from config where clave = 'vapid_privada'", tuples=True)
        if pem.strip(): enviar_fn = lambda sub, carga: enviar_push(pem, sub, carga, remitente)
    txt = psql(f"select coalesce(jsonb_agg(t), '[]'::jsonb) from eventos_continua_pendientes({lit(fecha)}, {lit(grupo)}) t", tuples=True).strip()
    filas = json.loads(txt or '[]'); n = {'plaza': 0, 'vuelve': 0}; mails = 0
    for r in filas:
        titulo, corto, asunto, titular, parrafo = _txt_evento(r, fecha)
        enviado = False
        if enviar_fn:
            subs = json.loads(psql(f"select coalesce(jsonb_agg(t), '[]'::jsonb) from (select endpoint, p256dh, auth from push_suscripciones where user_id = {lit(r['user_id'])}) t", tuples=True).strip() or '[]')
            carga = {'title': titulo, 'body': corto, 'url': '/', 'tag': f'evento-{r["tipo"]}-{grupo}-{fecha}'}
            for s in subs:
                try: enviar_fn({'endpoint': s['endpoint'], 'keys': {'p256dh': s['p256dh'], 'auth': s['auth']}}, carga); enviado = True
                except Exception as e:
                    cod = getattr(getattr(e, 'response', None), 'status_code', None)
                    if cod in (404, 410): psql(f"delete from push_suscripciones where endpoint = {lit(s['endpoint'])}")
                    else: print('eventos push: error', cod, repr(e)[:120])
        if clave and r.get('quiere_email') and r.get('email') and mails < MAXIMO:
            baja = f'{WEB}#baja={r["token"]}'
            h = (f'<div style="font-family:Arial,sans-serif;font-size:15px;color:#1a2433;max-width:560px"><h2 style="margin:0 0 8px">{html.escape(titular)}</h2><p style="margin:0">{html.escape(parrafo)}</p>'
                 f'<p style="margin:20px 0 6px"><a href="{WEB}" style="background:#0F7B8A;color:#fff;padding:10px 16px;border-radius:8px;text-decoration:none;display:inline-block">Abrir DocentsCV</a></p>'
                 f'<p style="font-size:12px;color:#667;margin-top:24px">Recibes este aviso porque lo tienes activado en Mi apartado de DocentsCV. <a href="{baja}">Dejar de recibir avisos</a>.</p></div>')
            t = f'{titular}\n\n{parrafo}\n\nAbrir DocentsCV: {WEB}\n\nPara dejar de recibir avisos: {baja}\n'
            try: enviar_mail(clave, remitente, r['email'], asunto, h, t, baja); enviado = True; mails += 1
            except urllib.error.HTTPError as e: print('eventos email: error de Brevo', e.code, e.read().decode()[:200])
            except Exception as e: print('eventos email: error', repr(e)[:200])
        if enviado:
            psql(f"insert into avisos_evento(user_id, fecha, grupo, tipo) values ({lit(r['user_id'])}, {lit(fecha)}, {lit(grupo)}, {lit(r['tipo'])}) on conflict do nothing")
            if r['tipo'] == 'vuelve':   # que no reciba además el aviso genérico «sigues sin plaza»
                psql(f"insert into avisos_continua(user_id, fecha, grupo) values ({lit(r['user_id'])}, {lit(fecha)}, {lit(grupo)}) on conflict do nothing")
            n[r['tipo']] += 1
    print(f'eventos continua ({grupo}): {n["plaza"]} con plaza nueva, {n["vuelve"]} que vuelven a la bolsa, {mails} email(s)')
    return n['plaza'] + n['vuelve']


# ---------- alertas por distancia: plazas de tus bolsas a menos de X km de tu domicilio ----------
def avisar_dist(psql, lit, tipo, fecha, enviar_fn=None):
    """Aviso push a quien ha pedido alertas por distancia (tipo: 'ofertas' o 'dificil'). Una vez por persona y publicación."""
    if fecha < (datetime.date.today() - datetime.timedelta(days=1)).isoformat(): print('push distancia: publicación antigua, no se avisa'); return 0
    remitente = os.environ.get('BREVO_SENDER', '').strip() or 'docentscv@gmail.com'
    if enviar_fn is None:
        pem = psql("select valor from config where clave = 'vapid_privada'", tuples=True)
        if not pem.strip(): print('push distancia: aún no hay claves'); return 0
        enviar_fn = lambda sub, carga: enviar_push(pem, sub, carga, remitente)
    txt = psql(f"select coalesce(jsonb_agg(t), '[]'::jsonb) from push_dist_pendientes({lit(tipo)}, {lit(fecha)}) t", tuples=True).strip()
    usuarios, quitar, ok = {}, [], 0
    for r in json.loads(txt or '[]'): usuarios.setdefault(r['user_id'], []).append(r)
    for uid, subs in usuarios.items():
        r0 = subs[0]; n = r0['n']
        que = 'ofertada' if tipo == 'ofertas' else 'de difícil cobertura'
        cuerpo = (f'La más cercana, a unos {r0["km"]} km: {r0["cerca"]}.' if n > 1 else f'A unos {r0["km"]} km: {r0["cerca"]}.') + ' ¡No lo dejes pasar!'
        carga = {'title': f'📍 {n} plaza{"s" if n != 1 else ""} {que}{"s" if n != 1 else ""} a menos de {r0["radio"]} km de casa'.replace('de difícil coberturas', 'de difícil cobertura'),
                 'body': cuerpo, 'url': '/', 'tag': f'dist-{tipo}-{fecha}'}
        enviado = False
        for s in subs:
            try: enviar_fn({'endpoint': s['endpoint'], 'keys': {'p256dh': s['p256dh'], 'auth': s['auth']}}, carga); enviado = True
            except Exception as e:
                cod = getattr(getattr(e, 'response', None), 'status_code', None)
                if cod in (404, 410): quitar.append(s['endpoint'])
                else: print('push distancia: error', cod, repr(e)[:120])
        if enviado:
            psql(f"insert into dist_avisos(user_id, tipo, fecha) values ({lit(uid)}, {lit(tipo)}, {lit(fecha)}) on conflict do nothing"); ok += 1
    for ep in quitar: psql(f"delete from push_suscripciones where endpoint = {lit(ep)}")
    print(f'push distancia ({tipo}): {ok} usuario(s) avisado(s)')
    return ok


# ---------- favoritos: plazas adjudicadas en tus centros favoritos (adjudicación continua) ----------
def avisar_fav_continua(psql, lit, fecha, grupo, enviar_fn=None):
    """Push a quien tiene un centro favorito en el que se ha adjudicado una plaza de sus bolsas en esta continua."""
    if fecha < (datetime.date.today() - datetime.timedelta(days=2)).isoformat(): print('push fav continua: lista antigua, no se avisa'); return 0
    remitente = os.environ.get('BREVO_SENDER', '').strip() or 'docentscv@gmail.com'
    if enviar_fn is None:
        pem = psql("select valor from config where clave = 'vapid_privada'", tuples=True)
        if not pem.strip(): print('push fav continua: aún no hay claves'); return 0
        enviar_fn = lambda sub, carga: enviar_push(pem, sub, carga, remitente)
    txt = psql(f"select coalesce(jsonb_agg(t), '[]'::jsonb) from push_fav_continua_pendientes({lit(fecha)}, {lit(grupo)}) t", tuples=True).strip()
    usuarios, quitar, ok, tipo = {}, [], 0, f'continua_{grupo}'
    for r in json.loads(txt or '[]'): usuarios.setdefault(r['user_id'], []).append(r)
    for uid, subs in usuarios.items():
        r0 = subs[0]; cen = r0['centros'] or []; n = r0['n']
        donde = ', '.join(cen[:2]) + (f' y {len(cen) - 2} más' if len(cen) > 2 else '')
        carga = {'title': f'⭐ Se ha{"n" if n != 1 else ""} adjudicado {n} plaza{"s" if n != 1 else ""} en tus centros favoritos',
                 'body': f'{donde}. Llegó hasta el puesto {r0["pos_max"]} de la bolsa: mira en DocentsCV si ibas por delante.',
                 'url': '/', 'tag': f'favc-{grupo}-{fecha}'}
        enviado = False
        for s in subs:
            try: enviar_fn({'endpoint': s['endpoint'], 'keys': {'p256dh': s['p256dh'], 'auth': s['auth']}}, carga); enviado = True
            except Exception as e:
                cod = getattr(getattr(e, 'response', None), 'status_code', None)
                if cod in (404, 410): quitar.append(s['endpoint'])
                else: print('push fav continua: error', cod, repr(e)[:120])
        if enviado:
            psql(f"insert into fav_avisos(user_id, tipo, fecha) values ({lit(uid)}, {lit(tipo)}, {lit(fecha)}) on conflict do nothing"); ok += 1
    for ep in quitar: psql(f"delete from push_suscripciones where endpoint = {lit(ep)}")
    print(f'push fav continua ({grupo}): {ok} usuario(s) avisado(s)')
    return ok


# ---------- resumen semanal (domingo por la tarde): push y/o email ----------
def _lineas_resumen(r):
    lin = []
    for b in r.get('bolsas') or []:
        nom = (b.get('bolsa') or '').strip().capitalize()
        if b.get('estado') == 1: lin.append(f'{nom}: tienes plaza adjudicada 🎉'); continue
        a, h = b.get('antes'), b.get('ahora')
        if a and h and a != h: lin.append(f'{nom}: del puesto {a} al {h} ({"subes " + str(a - h) if h < a else "bajas " + str(h - a)})')
        elif h: lin.append(f'{nom}: sigues en el puesto {h}')
    n = r.get('ofertadas') or 0
    if n: lin.append(f'{n} plaza{"s" if n != 1 else ""} ofertada{"s" if n != 1 else ""} esta semana en tus bolsas'
                     + (f', {r["cerca"]} a menos de {r["radio"]} km de casa' if r.get('cerca') else ''))
    return lin


def resumen_semanal(psql, lit, hoy=None, enviar_mail=enviar, enviar_fn=None, forzar=False):
    """Se ejecuta en cada pasada del procesador, pero solo actúa el domingo a partir de las 18:00 (hora de Madrid)
    y una vez por persona y semana (tabla resumen_enviado)."""
    try:
        from zoneinfo import ZoneInfo
        ahora = datetime.datetime.now(ZoneInfo('Europe/Madrid'))
    except Exception:
        ahora = datetime.datetime.utcnow() + datetime.timedelta(hours=1)
    hoy = hoy or ahora.date()
    if not forzar and (hoy.weekday() != 6 or ahora.hour < 18): return 0
    lunes = hoy - datetime.timedelta(days=hoy.weekday())
    clave = os.environ.get('BREVO_API_KEY', '').strip().strip('"\'')
    remitente = os.environ.get('BREVO_SENDER', '').strip() or 'docentscv@gmail.com'
    if enviar_fn is None:
        pem = psql("select valor from config where clave = 'vapid_privada'", tuples=True)
        if pem.strip(): enviar_fn = lambda sub, carga: enviar_push(pem, sub, carga, remitente)
    txt = psql(f"select coalesce(jsonb_agg(t), '[]'::jsonb) from resumen_semanal_pendientes({lit(lunes.isoformat())}) t", tuples=True).strip()
    filas = json.loads(txt or '[]'); ok = mails = 0
    for r in filas:
        lin = _lineas_resumen(r)
        if not lin: continue
        enviado = False
        if enviar_fn and r.get('tiene_push'):
            subs = json.loads(psql(f"select coalesce(jsonb_agg(t), '[]'::jsonb) from (select endpoint, p256dh, auth from push_suscripciones where user_id = {lit(r['user_id'])}) t", tuples=True).strip() or '[]')
            carga = {'title': '📊 Tu semana en las bolsas', 'body': ' · '.join(lin)[:230], 'url': '/', 'tag': f'resumen-{lunes}'}
            for s in subs:
                try: enviar_fn({'endpoint': s['endpoint'], 'keys': {'p256dh': s['p256dh'], 'auth': s['auth']}}, carga); enviado = True
                except Exception as e:
                    cod = getattr(getattr(e, 'response', None), 'status_code', None)
                    if cod in (404, 410): psql(f"delete from push_suscripciones where endpoint = {lit(s['endpoint'])}")
                    else: print('resumen push: error', cod, repr(e)[:120])
        if clave and r.get('quiere_email') and r.get('email') and mails < MAXIMO:
            baja = f'{WEB}#baja={r["token"]}'
            items = ''.join(f'<li style="margin:4px 0">{html.escape(x)}</li>' for x in lin)
            h = (f'<div style="font-family:Arial,sans-serif;font-size:15px;color:#1a2433;max-width:560px"><h2 style="margin:0 0 8px">📊 Tu semana en las bolsas</h2>'
                 f'<p style="margin:0 0 6px">Resumen del {fmt(lunes.isoformat())} al {fmt((lunes + datetime.timedelta(days=6)).isoformat())}:</p><ul style="padding-left:20px;margin:0">{items}</ul>'
                 f'<p style="margin:20px 0 6px"><a href="{WEB}" style="background:#0F7B8A;color:#fff;padding:10px 16px;border-radius:8px;text-decoration:none;display:inline-block">Ver mi situación</a></p>'
                 f'<p style="font-size:12px;color:#667;margin-top:24px">Las posiciones son las de las listas oficiales publicadas; la probabilidad de plaza es orientativa. Puedes desactivar el resumen semanal en Mi apartado → Ajustes. <a href="{baja}">Dejar de recibir avisos por email</a>.</p></div>')
            t = 'Tu semana en las bolsas\n\n' + '\n'.join('- ' + x for x in lin) + f'\n\nVer mi situación: {WEB}\n\nDejar de recibir avisos por email: {baja}\n'
            try: enviar_mail(clave, remitente, r['email'], '📊 Tu semana en las bolsas · DocentsCV', h, t, baja); enviado = True; mails += 1
            except urllib.error.HTTPError as e: print('resumen email: error de Brevo', e.code, e.read().decode()[:200])
            except Exception as e: print('resumen email: error', repr(e)[:200])
        if enviado:
            psql(f"insert into resumen_enviado(user_id, semana) values ({lit(r['user_id'])}, {lit(lunes.isoformat())}) on conflict do nothing"); ok += 1
    print(f'resumen semanal: {ok} usuario(s), {mails} email(s)')
    return ok


# ---------- personas que se registraron antes de salir en ninguna lista ----------
def vincular_pendientes(psql, lit, enviar_mail=enviar):
    """Vincula a quien dejó su nombre pendiente y ya aparece en una lista, y le avisa por email (aviso de servicio, no publicitario)."""
    txt = psql("select coalesce(jsonb_agg(t), '[]'::jsonb) from vincular_pendientes() t", tuples=True).strip()
    filas = json.loads(txt or '[]')
    clave = os.environ.get('BREVO_API_KEY', '').strip().strip('"\'')
    remitente = os.environ.get('BREVO_SENDER', '').strip() or 'docentscv@gmail.com'
    mails = 0
    for r in filas:
        if not (clave and r.get('email')): continue
        h = (f'<div style="font-family:Arial,sans-serif;font-size:15px;color:#1a2433;max-width:560px"><h2 style="margin:0 0 8px">Ya apareces en las listas 🎉</h2>'
             f'<p style="margin:0">Te hemos encontrado en las listas oficiales como <strong>{html.escape(r.get("nombre") or "")}</strong> y ya hemos vinculado tu cuenta. '
             f'Entra en Mi apartado para ver tu puesto, tu probabilidad de plaza y activar los avisos.</p>'
             f'<p style="margin:20px 0 6px"><a href="{WEB}" style="background:#0F7B8A;color:#fff;padding:10px 16px;border-radius:8px;text-decoration:none;display:inline-block">Ver mi situación</a></p>'
             f'<p style="font-size:12px;color:#667;margin-top:24px">Recibes este correo porque pediste que te avisáramos cuando aparecieras en las listas. Si no eres tú, escríbenos desde «Sugerencias y reclamaciones».</p></div>')
        t = f'Ya apareces en las listas\n\nTe hemos encontrado como {r.get("nombre")} y ya hemos vinculado tu cuenta.\n\nVer mi situación: {WEB}\n'
        try: enviar_mail(clave, remitente, r['email'], 'Ya apareces en las listas · DocentsCV', h, t, None); mails += 1
        except Exception as e: print('pendientes email: error', repr(e)[:200])
    if filas: print(f'pendientes: {len(filas)} cuenta(s) vinculada(s), {mails} email(s)')
    return len(filas)


# ---------- recordatorio puntual: activa las notificaciones ----------
def recordar_push(psql, lit, enviar_mail=enviar, simular=False):
    """Envío puntual (se lanza a mano, no en cada pasada) para quien tiene la cuenta activa hoy (prueba o pagado),
    quiere avisos por email, y todavía no ha activado las notificaciones push en ningún dispositivo."""
    clave = os.environ.get('BREVO_API_KEY', '').strip().strip('"\'')
    if not clave and not simular: print('recordar_push: falta el secreto BREVO_API_KEY; no se envía nada'); return 0
    remitente = os.environ.get('BREVO_SENDER', '').strip() or 'docentscv@gmail.com'
    txt = psql("""
        select coalesce(jsonb_agg(t), '[]'::jsonb) from (
            select p.id as user_id, p.avisos_token as token, au.email as email
            from perfiles p
            join auth.users au on au.id = p.id
            join accesos a on a.user_id = p.id
            where p.avisos = true and au.email is not null
            and (a.pagado_hasta >= current_date or a.prueba_inicio >= current_date - 14)
            and not exists (select 1 from push_suscripciones ps where ps.user_id = p.id)
        ) t
    """, tuples=True).strip()
    filas = json.loads(txt or '[]')
    print(f'recordar_push: {len(filas)} destinatario(s) sin notificaciones activadas y con cuenta activa hoy')
    if simular: return len(filas)
    mails = 0
    for r in filas[:MAXIMO]:
        baja = f'{WEB}#baja={r["token"]}'
        h = (f'<div style="font-family:Arial,sans-serif;font-size:15px;color:#1a2433;max-width:560px"><h2 style="margin:0 0 8px">🔔 Activa las notificaciones</h2>'
             f'<p style="margin:0 0 10px">Para que no se te escape ninguna plaza, puedes activar un aviso en tu móvil u ordenador: en cuanto se publiquen plazas ofertadas en tus bolsas, te llega una notificación al instante, sin tener que entrar a mirar.</p>'
             f'<p style="margin:0 0 10px">Es opcional, tarda diez segundos y puedes desactivarlo cuando quieras desde <b>Mi apartado → Ajustes y avisos</b>.</p>'
             f'<p style="margin:20px 0 6px"><a href="{WEB}" style="background:#0F7B8A;color:#fff;padding:10px 16px;border-radius:8px;text-decoration:none;display:inline-block">Activar notificaciones</a></p>'
             f'<p style="font-size:12px;color:#667;margin-top:24px">Recibes este correo porque tienes avisos activados en DocentsCV. <a href="{baja}">Dejar de recibir avisos por email</a>.</p></div>')
        t = ('Activa las notificaciones\n\nPara que no se te escape ninguna plaza, activa un aviso en tu móvil u ordenador: en cuanto se '
             'publiquen plazas ofertadas en tus bolsas, te llega una notificación al instante.\n\nEs opcional y lo activas en Mi apartado → '
             f'Ajustes y avisos: {WEB}\n\nDejar de recibir avisos por email: {baja}\n')
        try: enviar_mail(clave, remitente, r['email'], '🔔 Activa las notificaciones y no te pierdas ninguna plaza · DocentsCV', h, t, baja); mails += 1
        except urllib.error.HTTPError as e: print('recordar_push: error de Brevo', e.code, e.read().decode()[:200])
        except Exception as e: print('recordar_push: error', repr(e)[:200])
    print(f'recordar_push: {mails} email(s) enviado(s)')
    return mails


# ---------- envío puntual: presentar los avisos personalizados (Telegram + email) ----------
def recordar_canales(psql, lit, enviar_mail=enviar, simular=False):
    """Envío puntual (se lanza a mano, no en cada pasada) a quien tiene la cuenta activa hoy (prueba o pagado)
    y email conocido, contándole que puede recibir avisos PERSONALIZADOS a sus plazas y su posición, tanto
    por Telegram (bot @docentscv_robot) como por email. Se envía independientemente de si ya tiene marcado
    «avisos» o no, porque es precisamente lo que se le está explicando que puede activar."""
    clave = os.environ.get('BREVO_API_KEY', '').strip().strip('"\'')
    if not clave and not simular: print('recordar_canales: falta el secreto BREVO_API_KEY; no se envía nada'); return 0
    remitente = os.environ.get('BREVO_SENDER', '').strip() or 'docentscv@gmail.com'
    txt = psql("""
        select coalesce(jsonb_agg(t), '[]'::jsonb) from (
            select p.id as user_id, p.avisos_token as token, au.email as email
            from perfiles p
            join auth.users au on au.id = p.id
            join accesos a on a.user_id = p.id
            where au.email is not null
            and (a.pagado_hasta >= current_date or a.prueba_inicio >= current_date - 14)
            and not exists (select 1 from admins x where x.user_id = p.id)
        ) t
    """, tuples=True).strip()
    filas = json.loads(txt or '[]')
    print(f'recordar_canales: {len(filas)} destinatario(s) con cuenta activa hoy y email conocido')
    if simular: return len(filas)
    mails = 0
    for r in filas[:MAXIMO]:
        baja = f'{WEB}#baja={r["token"]}'
        h = (f'<div style="font-family:Arial,sans-serif;font-size:15px;color:#1a2433;max-width:560px">'
             f'<h2 style="margin:0 0 10px">🔔📲 Avisos personalizados, solo para ti</h2>'
             f'<p style="margin:0 0 10px">DocentsCV puede avisarte en cuanto cambie algo en TUS bolsas, sin que tengas que entrar a mirar. '
             f'Puedes activar uno de los dos canales, o los dos:</p>'
             f'<p style="margin:0 0 4px"><b>📲 Telegram</b> — un bot (@docentscv_robot) te escribe solo a ti:</p>'
             f'<ul style="margin:0 0 10px;padding-left:20px">'
             f'<li>en cuanto salgan plazas de tu especialidad (con la más cercana a tu casa, si nos indicas dónde vives)</li>'
             f'<li>cada miércoles, cuántas personas tienes delante en tus bolsas</li></ul>'
             f'<p style="margin:0 0 4px"><b>✉️ Email</b> — te llega un correo:</p>'
             f'<ul style="margin:0 0 10px;padding-left:20px">'
             f'<li>cuando te adjudican una plaza o vuelves a estar en la bolsa</li>'
             f'<li>cuando salen plazas ofertadas en tus especialidades</li>'
             f'<li>cada domingo, un resumen con tu posición de la semana</li></ul>'
             f'<p style="margin:0 0 10px">Es opcional, tarda diez segundos y lo activas (o lo desactivas) cuando quieras desde <b>Mi apartado → Ajustes y avisos</b>.</p>'
             f'<p style="margin:20px 0 6px"><a href="{WEB}" style="background:#0F7B8A;color:#fff;padding:10px 16px;border-radius:8px;text-decoration:none;display:inline-block">Activar mis avisos</a></p>'
             f'<p style="font-size:12px;color:#667;margin-top:24px">Recibes este correo porque tienes una cuenta activa en DocentsCV. <a href="{baja}">Dejar de recibir avisos por email</a>.</p></div>')
        t = ('Avisos personalizados, solo para ti\n\n'
             'DocentsCV puede avisarte en cuanto cambie algo en tus bolsas, sin que tengas que entrar a mirar. Puedes activar uno de estos dos canales, o los dos:\n\n'
             '- Telegram: un bot (@docentscv_robot) te escribe solo a ti cuando salgan plazas de tu especialidad, y cada miércoles cuántas personas tienes delante.\n'
             '- Email: un correo cuando te adjudican una plaza o vuelves a la bolsa, cuando salen plazas de tus especialidades, y un resumen cada domingo con tu posición.\n\n'
             f'Actívalo en Mi apartado → Ajustes y avisos: {WEB}\n\nDejar de recibir avisos por email: {baja}\n')
        try: enviar_mail(clave, remitente, r['email'], '🔔📲 Avisos personalizados a tus plazas y tu posición · DocentsCV', h, t, baja); mails += 1
        except urllib.error.HTTPError as e: print('recordar_canales: error de Brevo', e.code, e.read().decode()[:200])
        except Exception as e: print('recordar_canales: error', repr(e)[:200])
    print(f'recordar_canales: {mails} email(s) enviado(s)')
    return mails


COHORTE_PRORROGA = ['2026-11-15', '2026-11-16']   # prueba_inicio de quienes cumplen 15 días el 30/11 y el 1/12/2026
                                                   # (confirmado por diagnóstico: 51 con inicio 15/11, 7 con inicio 16/11)
DIAS_EXTENSION = 10
MOTIVOS_PRORROGA = [
    ('no_hecho_falta', 'Todavía no me ha hecho falta'),
    ('no_confio', 'No sé si confiar en una web nueva'),
    ('precio', 'El precio no me convence'),
    ('olvido', 'Se me olvidó'),
]
# OJO (pendiente del visto bueno de Fede antes del primer envío real, no de una duda técnica):
# el diagnóstico puntual del 2/12 confirmó que `accesos.origen` SOLO distingue el origen del acceso
# (null = normal, 'regalo' = gratis, 'stripe' = pago), no el canal de captación (eso se mide aparte).
# Por eso la actualización de abajo marca origen='regalo' en estas 58 cuentas: así no cuentan como
# pago real en el panel de administración ni en el embudo, solo como prórroga gratuita. Aun así,
# ACTUALIZAR_BD_CONFIRMADO se queda en False hasta que Fede diga que se envíe de verdad (afecta a
# datos de pago de 58 personas reales y envía un correo a cada una; no tiene vuelta atrás fácil).
ACTUALIZAR_BD_CONFIRMADO = True   # confirmado por Fede el 2/12/2026: origen='regalo' ok, enviar hoy con enlaces mailto

def candidatos_prorroga(psql, lit):
    """Quienes cumplieron el día 15 de prueba el 30/11 o el 1/12/2026 y hoy siguen sin pagar (ni de regalo)."""
    fechas = ','.join(lit(f) for f in COHORTE_PRORROGA)
    txt = psql(f"""
        select coalesce(jsonb_agg(t), '[]'::jsonb) from (
            select p.id as user_id, p.avisos_token as token, au.email as email,
                   a.prueba_inicio::text as prueba_inicio,
                   (a.prueba_inicio + (14 + {DIAS_EXTENSION}))::text as nueva_fecha
            from perfiles p
            join auth.users au on au.id = p.id
            join accesos a on a.user_id = p.id
            where a.prueba_inicio in ({fechas})
            and (a.pagado_hasta is null or a.pagado_hasta < current_date)
            and au.email is not null
        ) t
    """, tuples=True).strip()
    return json.loads(txt or '[]')

def prorroga_prueba(psql, lit, enviar_mail=enviar, simular=True):
    """Envío PUNTUAL (se lanza a mano, una vez): a quien cumplió el día 15 de prueba el 30/11 o el 1/12/2026
    y sigue sin pagar, le avisa de una prórroga de 10 días y le pide el motivo en 1 clic (ver LEEME / doc de
    estrategia). Por ahora SOLO CUENTA e informa, aunque se lance con simular=False: la actualización real
    de accesos y el envío de los correos están pendientes del visto bueno de Fede (ACTUALIZAR_BD_CONFIRMADO)."""
    filas = candidatos_prorroga(psql, lit)
    print(f'prorroga_prueba: {len(filas)} persona(s) cumplieron el día 15 el 30/11 o el 1/12/2026 y siguen sin pagar')
    if not ACTUALIZAR_BD_CONFIRMADO:
        print('prorroga_prueba: ACTUALIZAR_BD_CONFIRMADO=False, así que no se toca accesos ni se envía nada todavía '
              '(falta el visto bueno de Fede para el envío real). Pon ACTUALIZAR_BD_CONFIRMADO=True en avisos.py cuando lo confirme.')
        return len(filas)
    if simular:
        return len(filas)
    clave = os.environ.get('BREVO_API_KEY', '').strip().strip('"\'')
    if not clave: print('prorroga_prueba: falta el secreto BREVO_API_KEY; no se envía nada'); return 0
    remitente = os.environ.get('BREVO_SENDER', '').strip() or 'docentscv@gmail.com'
    # Actualiza accesos: 10 días más desde el fin de los 15 de prueba, para quien siga sin pagar en este instante
    # (una comprobación de más, por si alguien pagó entre el conteo y el envío).
    fechas = ','.join(lit(f) for f in COHORTE_PRORROGA)
    psql(f"""
        update accesos set pagado_hasta = (prueba_inicio + (14 + {DIAS_EXTENSION})), origen = 'regalo'
        where prueba_inicio in ({fechas}) and (pagado_hasta is null or pagado_hasta < current_date)
    """)
    mails = 0
    for r in filas[:MAXIMO]:
        baja = f'{WEB}#baja={r["token"]}'
        asunto_motivo = lambda m: urllib.parse.quote(f'Motivo (prueba DocentsCV): {m}')
        enlaces = ''.join(
            f'<p style="margin:4px 0"><a href="mailto:docentscv@gmail.com?subject={asunto_motivo(txt)}">{html.escape(txt)}</a></p>'
            for _clave, txt in MOTIVOS_PRORROGA)
        h = (f'<div style="font-family:Arial,sans-serif;font-size:15px;color:#1a2433;max-width:560px">'
             f'<h2 style="margin:0 0 8px">🎁 10 días más de prueba, sin hacer nada</h2>'
             f'<p style="margin:0 0 10px">Tu prueba de 15 días ha terminado y todavía no te has decidido a pagar. En vez de cerrarte '
             f'el acceso, te damos <b>10 días más gratis</b> — ya están activos, no hace falta que hagas nada.</p>'
             f'<p style="margin:0 0 6px"><b>¿Nos dices por qué no has pagado todavía?</b> Un clic y listo:</p>{enlaces}'
             f'<p style="margin:16px 0 10px">Y si lo que quieres es conseguir la app gratis: en <b>Mi apartado → Ajustes</b> tienes tu '
             f'código personal para invitar a compañeros. Si 3 se registran con él y pagan, tu curso es gratis.</p>'
             f'<p style="margin:0 0 10px">Pasados estos 10 días no habrá más prórrogas automáticas.</p>'
             f'<p style="margin:20px 0 6px"><a href="{WEB}" style="background:#0F7B8A;color:#fff;padding:10px 16px;border-radius:8px;text-decoration:none;display:inline-block">Entrar en DocentsCV</a></p>'
             f'<p style="font-size:12px;color:#667;margin-top:24px">Recibes este correo porque tu cuenta de DocentsCV sigue activa. <a href="{baja}">Dejar de recibir avisos por email</a>.</p></div>')
        t = ('10 días más de prueba, sin hacer nada\n\nTu prueba de 15 días ha terminado y todavía no te has decidido a pagar. Te damos '
             '10 días más gratis, ya están activos.\n\n¿Nos dices por qué? Responde a este correo con el motivo.\n\n'
             f'Tu código de invitación está en Mi apartado → Ajustes: si 3 compañeros se registran con él y pagan, tu curso es gratis.\n\n'
             f'Pasados estos 10 días no habrá más prórrogas automáticas.\n\nEntrar en DocentsCV: {WEB}\n\n'
             f'Dejar de recibir avisos por email: {baja}\n')
        try:
            enviar_mail(clave, remitente, r['email'], '🎁 10 días más de prueba en DocentsCV (y nos encantaría saber por qué)', h, t, baja)
            mails += 1
        except urllib.error.HTTPError as e: print('prorroga_prueba: error de Brevo', e.code, e.read().decode()[:200])
        except Exception as e: print('prorroga_prueba: error', repr(e)[:200])
    print(f'prorroga_prueba: {mails} email(s) enviado(s), accesos extendidos para {len(filas)} persona(s)')
    return mails


def marcar_vivo(psql, lit):
    """Marca de «estoy vivo» para el vigilante: hora de la última pasada completa del procesador."""
    psql("insert into config(clave, valor) values ('procesador_ok', to_char(now() at time zone 'utc', 'YYYY-MM-DD\"T\"HH24:MI:SS\"+00:00\"')) "
         "on conflict (clave) do update set valor = excluded.valor")
