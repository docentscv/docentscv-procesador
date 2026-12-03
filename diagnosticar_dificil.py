import buscar_pdfs as bp
import descargar_conselleria as dc

url = 'https://ceice.gva.es/es/web/rrhh-educacion/resolucion'
st, t = bp.leer(url)
print('status:', st, 'len html:', len(t))
enlaces = bp.enlaces_pdf(t, url)
print(f'\n{len(enlaces)} enlaces PDF encontrados en la pagina:')
for u in enlaces:
    n = bp.nombre_de(u)
    m = dc.NOM.match(n)
    print(f'  nombre={n!r}  match_patron={bool(m)}  url={u}')
