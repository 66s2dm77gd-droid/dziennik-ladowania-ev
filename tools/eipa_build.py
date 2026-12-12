#!/usr/bin/env python3
"""Pobiera dane EIPA (UDT) i zapisuje odchudzony plik stacji dla aplikacji.

Użycie:
  EIPA_KEY=... python3 tools/eipa_build.py data/eipa.json
  EIPA_DIR=/katalog/z/plikami python3 tools/eipa_build.py data/eipa.json   (pliki już pobrane)

Każde uruchomienie pobiera 5 plików statycznych i 1 dynamiczny – mieści się w limitach
EIPA (10 statycznych i 240 dynamicznych na godzinę).
"""
import json, os, sys, time, urllib.request
from collections import defaultdict

BASE = 'https://eipa.udt.gov.pl/reader/export-data/{}/{}'
FILES = ['operator', 'pool', 'station', 'point', 'dynamic']
DC_IFACE = {11, 29, 30, 35}          # CHAdeMO, CCS2, CCS1, IEC-309-2-DC
T2_IFACE = {10, 17}                  # Type 2 gniazdo / z kablem
MAX_SANE_KWH = 8.0                   # wyższe "ceny" to błędy operatorów


def load(name):
    d = os.environ.get('EIPA_DIR')
    if d:
        with open(os.path.join(d, name + '.json'), encoding='utf-8') as f:
            return json.load(f)
    key = os.environ['EIPA_KEY']
    for attempt in range(3):
        try:
            req = urllib.request.Request(BASE.format(name, key), headers={'User-Agent': 'ev-ladowanie-build'})
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.loads(r.read().decode('utf-8'))
        except Exception as e:  # pragma: no cover - sieć
            print(f'{name}: próba {attempt + 1} nieudana: {e}', file=sys.stderr)
            time.sleep(20)
    raise SystemExit(f'Nie udało się pobrać {name}')


def current_kwh(prices):
    """Ceny za kWh z najnowszego wpisu (operatorzy często trzymają historię)."""
    kwh = [p for p in prices or [] if p.get('unit') == 'kWh' and p.get('price') not in (None, '')]
    if not kwh:
        return [], ''
    last = max(p.get('ts', '') for p in kwh)
    cur = [p for p in kwh if p.get('ts', '') == last]
    vals = []
    for p in cur:
        try:
            v = float(str(p['price']).replace(',', '.'))
        except ValueError:
            continue
        if 0 <= v <= MAX_SANE_KWH:
            vals.append(v)
    lit = ' / '.join(sorted({(p.get('literal') or '').strip() for p in cur if p.get('literal')}))
    if lit.lower().startswith('see operator') or len(lit) < 6 or lit[:2].isdigit() or lit.startswith('PL*'):
        lit = ''
    return vals, lit[:90]


def main(out):
    ops = {o['id']: o for o in load('operator')['data']}
    pools = {p['id']: p for p in load('pool')['data'] if p.get('charging')}
    stations = {s['id']: s for s in load('station')['data'] if s.get('type') == 'E' and not s.get('suspended')}
    points = load('point')['data']
    dyn = load('dynamic')
    prices = {d['point_id']: d.get('prices') for d in dyn['data']}

    agg = defaultdict(lambda: {'ac': 0, 'dc': 0, 'n': 0, 'con': set(), 'pac': [], 'pdc': [], 'lit': set()})
    for pt in points:
        st = stations.get(pt.get('station_id'))
        if not st or st.get('pool_id') not in pools:
            continue
        a = agg[st['pool_id']]
        a['n'] += 1
        is_dc = any(c.get('mode') == 7 for c in pt.get('charging_solutions') or [])
        power = 0
        for c in pt.get('connectors') or []:
            ifs = set(c.get('interfaces') or [])
            pw = c.get('power') or 0
            power = max(power, pw)
            if ifs & DC_IFACE:
                is_dc = True
            if ifs & {29, 30}: a['con'].add('CCS')
            if 11 in ifs: a['con'].add('CHAdeMO')
            if ifs & T2_IFACE: a['con'].add('Typ 2')
        for c in pt.get('charging_solutions') or []:
            power = max(power, c.get('power') or 0)
        if is_dc:
            a['dc'] = max(a['dc'], power)
        else:
            a['ac'] = max(a['ac'], power)
        vals, lit = current_kwh(prices.get(pt['id']))
        (a['pdc'] if is_dc else a['pac']).extend(vals)
        if lit:
            a['lit'].add(lit)

    rows = []
    for pid, a in agg.items():
        p = pools[pid]
        if p.get('latitude') is None or p.get('longitude') is None:
            continue
        op = ops.get(p.get('operator_id'), {})
        opname = (p.get('operator_name') or op.get('short_name') or op.get('name') or '').strip()
        clean = lambda t: ' '.join(w for w in (t or '').replace('---', ' ').split() if w.upper() not in ('N/A', 'NA', '-')).strip(' ,')
        addr = clean(f"{p.get('street') or ''} {p.get('house_number') or ''}")
        name = clean(p.get('name')) or f"{opname} {p.get('city') or ''}".strip()
        r = lambda xs, f: round(f(xs), 2) if xs else None
        rows.append([
            pid, round(p['latitude'], 5), round(p['longitude'], 5),
            name[:70], (p.get('city') or '').strip(), addr[:60], opname[:50],
            round(a['ac']) or 0, round(a['dc']) or 0, a['n'], ','.join(sorted(a['con'])),
            r(a['pac'], min), r(a['pac'], max), r(a['pdc'], min), r(a['pdc'], max),
            ' · '.join(sorted(a['lit']))[:140],
        ])
    rows.sort(key=lambda x: x[0])
    data = {
        'generated': dyn.get('generated'),
        'source': 'EIPA – Ewidencja Infrastruktury Paliw Alternatywnych (UDT)',
        'cols': ['id', 'lat', 'lon', 'name', 'city', 'addr', 'op', 'ac', 'dc', 'n', 'con',
                 'acMin', 'acMax', 'dcMin', 'dcMax', 'note'],
        'rows': rows,
    }
    os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
    priced = sum(1 for x in rows if x[11] is not None or x[13] is not None)
    print(f'Zapisano {len(rows)} lokalizacji ({priced} z cenami) do {out}')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'data/eipa.json')
