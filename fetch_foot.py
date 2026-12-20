#!/usr/bin/env python3
"""Classements et calendriers de football (championnats européens).
Source : API publique d'ESPN (site.api.espn.com), sans clé.
Usage : python3 fetch_foot.py <dossier_sortie>
"""
import sys, os, json, time, datetime as dt, urllib.request
from concurrent.futures import ThreadPoolExecutor

OUT = sys.argv[1] if len(sys.argv) > 1 else 'data'
os.makedirs(OUT, exist_ok=True)
BASE = 'https://site.api.espn.com/apis'
LEAGUES = [
    ('fra.1', 'Ligue 1', 'France'), ('fra.2', 'Ligue 2', 'France'),
    ('eng.1', 'Premier League', 'Angleterre'), ('eng.2', 'Championship', 'Angleterre'),
    ('esp.1', 'Liga', 'Espagne'), ('ger.1', 'Bundesliga', 'Allemagne'), ('ita.1', 'Serie A', 'Italie'),
    ('por.1', 'Liga Portugal', 'Portugal'), ('ned.1', 'Eredivisie', 'Pays-Bas'), ('bel.1', 'Pro League', 'Belgique'),
    ('uefa.champions', 'Ligue des champions', 'Europe'), ('uefa.europa', 'Europa League', 'Europe'),
]

def get(url, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'programme-tv/1.0', 'Accept-Encoding': 'identity'})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode('utf-8'))
        except Exception as e:
            if i == tries - 1:
                print('échec', url, e)
                return None
            time.sleep(2 * (i + 1))

def tmin(iso):
    return int(dt.datetime.strptime(iso.replace('Z', '+0000'), '%Y-%m-%dT%H:%M%z').timestamp() // 60) if len(iso) <= 18 else \
        int(dt.datetime.fromisoformat(iso.replace('Z', '+00:00')).timestamp() // 60)

def score(c):
    s = c.get('score')
    if isinstance(s, dict):
        s = s.get('displayValue')
    try:
        return int(s)
    except (TypeError, ValueError):
        return None

def events(slug, tid, fixture):
    d = get(f'{BASE}/site/v2/sports/soccer/{slug}/teams/{tid}/schedule' + ('?fixture=true' if fixture else ''))
    out = []
    for e in (d or {}).get('events', []):
        c = e['competitions'][0]
        comp = {x['homeAway']: x for x in c['competitors']}
        if 'home' not in comp or 'away' not in comp:
            continue
        st = c['status']['type']
        out.append({
            't': tmin(e['date']),
            'h': comp['home']['team']['id'], 'hn': comp['home']['team']['displayName'],
            'a': comp['away']['team']['id'], 'an': comp['away']['team']['displayName'],
            'hs': score(comp['home']), 'as': score(comp['away']),
            'st': 'fin' if st.get('completed') else ('live' if st.get('state') == 'in' else 'prevu'),
            'tbd': bool(c.get('timeValid') is False),
        })
    return out

result = {'built': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'source': 'ESPN', 'leagues': []}
for slug, name, country in LEAGUES:
    d = get(f'{BASE}/v2/sports/soccer/{slug}/standings')
    if not d or not d.get('children'):
        print('pas de classement', slug); continue
    groups = []
    teams = {}
    for ch in d['children']:
        rows = []
        for x in ch['standings']['entries']:
            st = {s['name']: s.get('value') for s in x['stats']}
            tm = x['team']
            teams[tm['id']] = {'n': tm['displayName'], 's': tm.get('shortDisplayName') or tm['displayName'], 'ab': tm.get('abbreviation', '')}
            note = x.get('note') or {}
            rows.append([int(st.get('rank') or 0), tm['id'], int(st.get('gamesPlayed') or 0), int(st.get('wins') or 0),
                         int(st.get('ties') or 0), int(st.get('losses') or 0), int(st.get('pointsFor') or 0),
                         int(st.get('pointsAgainst') or 0), int(st.get('points') or 0), note.get('color', ''), note.get('description', '')])
        rows.sort(key=lambda r: r[0])
        groups.append({'n': ch.get('name', ''), 'rows': rows})
    season = d.get('children', [{}])[0].get('standings', {}).get('seasonDisplayName') or d.get('seasons', [{}])[0].get('displayName', '')
    matches = {}
    def team_sched(tid):
        return events(slug, tid, False) + events(slug, tid, True)
    with ThreadPoolExecutor(6) as ex:
        for evs in ex.map(team_sched, list(teams)):
            for m in evs:
                matches[(m['h'], m['a'], m['t'])] = m
    ms = sorted(matches.values(), key=lambda m: m['t'])
    result['leagues'].append({'id': slug, 'n': name, 'c': country, 'season': season, 'groups': groups, 'teams': teams,
                              'm': [[m['t'], m['h'], m['a'], m['hs'], m['as'], m['st'], 1 if m['tbd'] else 0] for m in ms]})
    print(slug, len(teams), 'équipes', len(ms), 'matchs')

with open(os.path.join(OUT, 'foot.json'), 'w') as f:
    json.dump(result, f, ensure_ascii=False, separators=(',', ':'))
print('ligues', len(result['leagues']))
