import descargar_conselleria as dc

cands = dc.candidatos()
print(f'candidatos() encuentra ahora {len(cands)}:')
for nom, u, tipo, cuerpo in cands:
    print(f'  - {nom} | tipo={tipo} | cuerpo={cuerpo}')
