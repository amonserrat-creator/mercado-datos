# Tipos de interés de EE. UU. para la página «Nuestras finanzas» (pestaña Mercado, vista «Tipos y curva»).
# Fuente: FRED (Banco de la Reserva Federal de St. Louis), datos públicos. Se ejecuta en GitHub Actions.
# Escribe data/tipos.json:
#   m: medias mensuales oficiales (GS2, GS10, FEDFUNDS) desde 1976-06; el mes en curso, si falta,
#      se añade como media de los datos diarios disponibles y se marca en m.parcial.
#   d: datos diarios de los últimos ~3 años (DGS2, DGS10, DFF) con la fecha de cada sesión.
#   fed: horquilla objetivo actual (DFEDTARL–DFEDTARU) y fecha del último cambio.
import csv, io, json, time, datetime, urllib.request

UA = {'User-Agent': 'Mozilla/5.0 (mercado-datos; +https://github.com/amonserrat-creator/mercado-datos)'}


def serie(sid, desde='1976-01-01'):
    url = 'https://fred.stlouisfed.org/graph/fredgraph.csv?id=%s&cosd=%s' % (sid, desde)
    err = None
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                txt = r.read().decode('utf-8')
            out = []
            for row in csv.reader(io.StringIO(txt)):
                if len(row) < 2 or not row[0][:1].isdigit():
                    continue
                v = row[1].strip()
                if v in ('', '.'):
                    continue
                out.append((row[0][:10], float(v)))
            if not out:
                raise ValueError('sin datos en ' + sid)
            return out
        except Exception as ex:
            err = ex
            time.sleep(5 * (k + 1))
    raise err


def main():
    M = {k: dict((d[:7], v) for d, v in serie(s)) for k, s in (('y2', 'GS2'), ('y10', 'GS10'), ('ff', 'FEDFUNDS'))}
    hace = (datetime.date.today() - datetime.timedelta(days=3 * 366)).isoformat()
    D = {k: dict(serie(s, hace)) for k, s in (('y2', 'DGS2'), ('y10', 'DGS10'), ('ff', 'DFF'))}
    hi = serie('DFEDTARU', '2008-12-01')
    lo = dict(serie('DFEDTARL', '2008-12-01'))

    # Mensual: meses con los tres datos oficiales.
    meses = sorted(set(M['y2']) & set(M['y10']) & set(M['ff']))
    parcial = None
    # Mes en curso (o meses recientes) sin dato oficial: media de los diarios disponibles.
    dias = sorted(set(D['y2']) & set(D['y10']))
    ult_mes = meses[-1]
    nuevos = sorted({d[:7] for d in dias if d[:7] > ult_mes})
    extra = {}
    for mm in nuevos:
        ds = [d for d in dias if d[:7] == mm]
        ff = [D['ff'][d] for d in ds if d in D['ff']]
        if not ds or not ff:
            continue
        extra[mm] = (round(sum(D['y2'][d] for d in ds) / len(ds), 2), round(sum(D['y10'][d] for d in ds) / len(ds), 2),
                     round(sum(ff) / len(ff), 2), len(ds), ds[-1])
    m = {'d': [], 'y2': [], 'y10': [], 'ff': []}
    for mm in meses:
        m['d'].append(mm); m['y2'].append(M['y2'][mm]); m['y10'].append(M['y10'][mm]); m['ff'].append(M['ff'][mm])
    for mm in sorted(extra):
        a, b, c, n, last = extra[mm]
        m['d'].append(mm); m['y2'].append(a); m['y10'].append(b); m['ff'].append(c)
        parcial = {'mes': mm, 'sesiones': n, 'hasta': last}
    m['parcial'] = parcial

    # Diario: sesiones con 2 y 10 años; el tipo efectivo es diario (incluye fines de semana): se toma el de esa fecha
    # o, si falta (se publica con un día de retraso), el último anterior.
    ffk = sorted(D['ff'])
    d = {'d': [], 'y2': [], 'y10': [], 'ff': []}
    j = 0; lastff = None
    for x in dias:
        while j < len(ffk) and ffk[j] <= x:
            lastff = D['ff'][ffk[j]]; j += 1
        d['d'].append(x); d['y2'].append(D['y2'][x]); d['y10'].append(D['y10'][x]); d['ff'].append(lastff)

    # Horquilla de la Fed y último cambio.
    ultimo = hi[-1]
    cambio = None
    for k in range(len(hi) - 1, 0, -1):
        if hi[k][1] != hi[k - 1][1]:
            cambio = {'fecha': hi[k][0], 'antes': [lo.get(hi[k - 1][0]), hi[k - 1][1]], 'despues': [lo.get(hi[k][0]), hi[k][1]]}
            break
    cambios = []
    for k in range(1, len(hi)):
        if hi[k][1] != hi[k - 1][1]:
            cambios.append([hi[k][0], hi[k][1]])
    fed = {'lo': lo.get(ultimo[0]), 'hi': ultimo[1], 'fecha': ultimo[0], 'cambio': cambio, 'cambios': cambios[-12:],
           'ff': {'d': ffk[-1], 'v': D['ff'][ffk[-1]]}}

    out = {'generado': datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ'),
           'fuente': 'FRED (Reserva Federal de St. Louis): GS2, GS10 y FEDFUNDS (medias mensuales); DGS2, DGS10 y DFF (diarios); DFEDTARL y DFEDTARU (horquilla objetivo)',
           'm': m, 'd': d, 'fed': fed}
    # Controles mínimos
    assert len(m['d']) > 500 and len(d['d']) > 500, 'serie demasiado corta'
    assert all(0 <= v < 25 for v in m['y2'] + m['y10'] + m['ff']), 'valor fuera de rango'
    json.dump(out, open('data/tipos.json', 'w'), separators=(',', ':'))
    print('OK', out['generado'], 'mensual', m['d'][0], '→', m['d'][-1], 'parcial', parcial, 'diario hasta', d['d'][-1],
          'Fed', fed['lo'], '–', fed['hi'], 'último cambio', cambio)


if __name__ == '__main__':
    main()
