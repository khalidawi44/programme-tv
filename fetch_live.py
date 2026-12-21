#!/usr/bin/env python3
"""Vrais horaires des événements sportifs (J-8 à J+9), pour distinguer direct et rediffusion.
Source : API publique d'ESPN (site.api.espn.com), sans clé.
Usage : python3 fetch_live.py <fichier_sortie.json>
"""
import sys, json, time, datetime as dt, urllib.request
from concurrent.futures import ThreadPoolExecutor

OUT = sys.argv[1] if len(sys.argv) > 1 else 'live.json'
SLUGS = [
    # football
    'soccer/fra.1', 'soccer/fra.2', 'soccer/fra.coupe_de_france', 'soccer/fra.super_cup',
    'soccer/eng.1', 'soccer/eng.2', 'soccer/eng.fa', 'soccer/eng.league_cup',
    'soccer/esp.1', 'soccer/esp.copa_del_rey', 'soccer/esp.super_cup', 'soccer/ger.1', 'soccer/ger.dfb_pokal',
    'soccer/ita.1', 'soccer/ita.coppa_italia', 'soccer/ita.super_cup', 'soccer/por.1', 'soccer/ned.1', 'soccer/bel.1',
    'soccer/sco.1', 'soccer/tur.1', 'soccer/sau.1', 'soccer/usa.1', 'soccer/mar.1',
    'soccer/uefa.champions', 'soccer/uefa.europa', 'soccer/uefa.europa.conf', 'soccer/uefa.nations',
    'soccer/caf.nations', 'soccer/fifa.friendly', 'soccer/fifa.worldq.uefa', 'soccer/fifa.cwc',
    'soccer/fra.w.1', 'soccer/eng.w.1', 'soccer/uefa.wchampions',
    # autres sports
    'basketball/nba', 'football/nfl', 'hockey/nhl', 'mma/ufc',
    'rugby/270559', 'rugby/267979', 'rugby/271937', 'rugby/180659', 'rugby/270557',
]

def get(url, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'programme-tv/1.0'})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode('utf-8'))
        except Exception:
            time.sleep(1.5 * (i + 1))
    return None

def tmin(iso):
    return int(dt.datetime.fromisoformat(iso.replace('Z', '+00:00')).timestamp() // 60)

today = dt.datetime.now(dt.timezone.utc).date()
days = [(today + dt.timedelta(days=k)).strftime('%Y%m%d') for k in range(-8, 10)]

def job(arg):
    slug, day = arg
    d = get(f'https://site.api.espn.com/apis/site/v2/sports/{slug}/scoreboard?dates={day}')
    out = []
    if not d:
        return out
    lg = (d.get('leagues') or [{}])[0].get('name', '')
    for e in d.get('events', []):
        try:
            t = tmin(e['date'])
        except Exception:
            continue
        sport = slug.split('/')[0]
        if sport == 'mma':
            out.append([t, sport, lg, '', '', e.get('name', '')])
            continue
        comp = e.get('competitions', [{}])[0]
        teams = {c.get('homeAway'): c.get('team', {}) for c in comp.get('competitors', [])}
        h, a = teams.get('home', {}), teams.get('away', {})
        if not h or not a:
            continue
        out.append([t, sport, lg, h.get('displayName', ''), a.get('displayName', ''), e.get('name', '')])
    return out

events = {}
with ThreadPoolExecutor(8) as ex:
    for res in ex.map(job, [(s, d) for s in SLUGS for d in days]):
        for ev in res:
            events[(ev[0], ev[3], ev[4], ev[5])] = ev
evs = sorted(events.values())
with open(OUT, 'w') as f:
    json.dump({'built': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'events': evs}, f, ensure_ascii=False)
print('événements', len(evs))
