#!/usr/bin/env python3
"""Construit les données du programme TV à partir des guides XMLTV publics.
Sources :
  - https://xmltvfr.fr/xmltv/xmltv.xml.gz  (chaînes françaises et francophones)
  - https://epgshare01.online/epgshare01/epg_ripper_*.xml.gz (Royaume-Uni, beIN international, Espagne, Italie, Allemagne, Portugal)
Usage : python3 build.py <dossier_sources> <dossier_sortie>
"""
import sys, os, re, json, gzip, unicodedata, datetime as dt
import xml.etree.ElementTree as ET

SRC = sys.argv[1] if len(sys.argv) > 1 else '../data'
OUT = sys.argv[2] if len(sys.argv) > 2 else 'data'
os.makedirs(OUT, exist_ok=True)

NOW = dt.datetime.now(dt.timezone.utc)
from zoneinfo import ZoneInfo
PARIS = ZoneInfo('Europe/Paris')
DAY0 = dt.datetime(NOW.astimezone(PARIS).year, NOW.astimezone(PARIS).month, NOW.astimezone(PARIS).day, tzinfo=PARIS)
NDAYS = 9
END = DAY0 + dt.timedelta(days=NDAYS)

# Ordre et liste des chaînes gratuites de la TNT française
TNT = ['TF1.fr', 'France2.fr', 'France3.fr', 'France5.fr', 'M6.fr', 'Arte.fr', 'LCP.fr', 'W9.fr', 'TMC.fr', 'TFX.fr',
       'Gulli.fr', 'BFMTV.fr', 'CNews.fr', 'LCI.fr', 'Franceinfo.fr', 'CStar.fr', 'T18.fr', 'NOVO19.fr', 'TF1SeriesFilms.fr',
       'LEquipe21.fr', '6ter.fr', 'Numero23.fr', 'RMCDecouverte.fr', 'Cherie25.fr', 'France4.fr']
TNT_NUM = {'TF1.fr': 1, 'France2.fr': 2, 'France3.fr': 3, 'France5.fr': 5, 'M6.fr': 6, 'Arte.fr': 7, 'LCP.fr': 8,
           'W9.fr': 9, 'TMC.fr': 10, 'TFX.fr': 11, 'Gulli.fr': 12, 'BFMTV.fr': 13, 'CNews.fr': 14, 'LCI.fr': 15,
           'Franceinfo.fr': 16, 'CStar.fr': 17, 'T18.fr': 18, 'NOVO19.fr': 19, 'TF1SeriesFilms.fr': 20,
           'LEquipe21.fr': 21, '6ter.fr': 22, 'Numero23.fr': 23, 'RMCDecouverte.fr': 24, 'Cherie25.fr': 25, 'France4.fr': 14.5}
SPORT_FR_ORDER = ['beINSPORTS1.fr', 'beINSPORTS2.fr', 'beINSPORTS3.fr', 'Ligue1Plus.fr', 'CanalPlus.fr', 'CanalPlusSport.fr',
                  'CanalPlusFoot.fr', 'CanalPlusSport360.fr', 'CanalPlusPremierLeague.fr', 'CanalPlusLigue1.fr', 'DAZN.fr',
                  'RMCSport1.fr', 'RMCSport2.fr', 'Eurosport1.fr', 'Eurosport2.fr', 'LEquipe21.fr', 'InfosportPlus.fr',
                  'SportEnFrance.fr', 'SportPlus.fr']
PAY_RE = re.compile(r'canal|bein|rmcsport|rmc sport|eurosport|dazn|ligue ?1 ?\+|ligue1plus|paramount|ocs|cine\+|cineplus|'
                    r'sky|tnt.?sport|premier.?sports|movistar|laliga|m\+|sport.?tv|sporttv|sport ?1|sportdigital|eleven|'
                    r'pickx|voo ?sport|infosport|golf|equidia|automoto|tva ?sports|rds|fightsport|alkass|max|box ?office|'
                    r'disney|nickelodeon|mtv|tcm|warner|comedy|syfy|13e ?rue|serie ?club|planete|ushuaia|histoire|'
                    r'national ?geo|discovery|paris premiere|teva|rtl9|ab1|polar|action|game ?one|j-one|mangas|boing|'
                    r'cartoon|tiji|piwi|canal ?j|trace|mcm|m6 ?music|melody|elle ?girl|novelas|e!|science|animaux|'
                    r'chasse|seasons|toute ?l.?histoire|crime|sport\+|sport plus|olt?v|psg ?tv|om ?tv', re.I)
FREE_FOREIGN = re.compile(r'^(BBC|ITV|Channel ?4|Channel ?5|5\.|E4|More4|Rai\.[123]\b|La ?Une|Tipik|La ?Trois|RTS|'
                          r'Tele ?Quebec|Radio-Canada|ICI|TV5|RTP|SIC|TVI|ARD|ZDF|Das ?Erste)', re.I)

SPORT_CAT = re.compile(r'sport|football|soccer|rugby|tennis|basket|hand|volley|cycl|athl|golf|boxe|boxing|combat|mma|'
                       r'f1|formule|moto|auto|ski|natation|swim|cricket|snooker|darts|fléchettes|hockey|nfl|nba|'
                       r'baseball|équitation|hippisme|course|racing|catch|wrestling|fussball|fútbol|calcio|futebol|deport', re.I)
FOOT_RE = re.compile(r'football|soccer|foot\b|ligue ?[12]\b|premier league|\bliga\b|laliga|serie a\b|bundesliga|'
                     r'champions league|ligue des champions|europa league|conference league|coupe de france|fa cup|'
                     r'carabao|efl\b|calcio|fútbol|futbol|futebol|fu(ss|ß)ball|copa del rey|coppa italia|dfb|'
                     r'coupe d.afrique|can 20|\bcan\b|eredivisie|liga portugal|super lig|süper lig|mls\b|uefa|fifa|'
                     r'première ligue|premiere ligue|ligue 1|ligue 2|national 1', re.I)
NOT_FOOT = re.compile(r'américain|american football|\bnfl\b|e-?sport|eligue|elig|fantasy|futsal|handball|volley|basket|rugby|hockey|starligue|tennis', re.I)
LIVE_RE = re.compile(r'\b(en direct|direct|live|en vivo|in diretta|ao vivo)\b', re.I)
NANTES_RE = re.compile(r'\bNantes\b|\bFCN\b|Canaris', re.I)

def norm(s):
    s = unicodedata.normalize('NFD', s or '')
    return ''.join(c for c in s if unicodedata.category(c) != 'Mn').lower()

def pdate(s):
    return dt.datetime.strptime(s[:20], '%Y%m%d%H%M%S %z') if len(s) >= 20 else dt.datetime.strptime(s[:14], '%Y%m%d%H%M%S').replace(tzinfo=dt.timezone.utc)

channels = {}   # key -> dict
progs = []      # tuples

def chan_pretty(cid, name, grp):
    if grp == 'int' and cid.endswith('.bein'):
        m = re.match(r'(?:NEW_)?(beIN[_-]SPORTS[_-]?(?:MAX)?[_-]?\d+|Alkass_\d+)(_(ENGLISH|FRENCH))?', cid, re.I)
        if m:
            base = m.group(1).replace('_', ' ').replace('-', ' ')
            base = re.sub(r'beIN SPORTS ?', 'beIN SPORTS ', base, flags=re.I).replace('  ', ' ')
            return base + (' English' if m.group(3) == 'ENGLISH' else ' Français' if m.group(3) == 'FRENCH' else '') + ' (MENA)'
    n = (name or cid).replace('.', ' ').strip()
    n = re.sub(r'\s+(HD|uk|de|es|it|pt)$', '', n)
    return n

def country_of(cid, grp):
    suf = cid.rsplit('.', 1)[-1]
    return {'fr': 'France', 'frdrom': 'Outre-mer', 'be': 'Belgique', 'ch': 'Suisse', 'ca': 'Canada', 'af': 'Afrique',
            'ci': "Côte d'Ivoire", 'sn': 'Sénégal', 'ne': 'Niger', 'ar': 'Algérie', 'uk': 'Royaume-Uni', 'us': 'États-Unis',
            'bein': 'Moyen-Orient', 'es': 'Espagne', 'it': 'Italie', 'de': 'Allemagne', 'pt': 'Portugal', 'cn': 'Chine',
            'br': 'Brésil'}.get(suf, suf)

def parse(path, grp, keep_chan=None, sport_only=False, lang_from_id=False):
    if not os.path.exists(path):
        print('source absente :', path); return
    seen = {}
    for ev, el in ET.iterparse(path, events=('end',)):
        if el.tag == 'channel':
            cid = el.get('id')
            seen[cid] = el.findtext('display-name') or cid
            el.clear()
        elif el.tag == 'programme':
            cid = el.get('channel')
            if keep_chan and not keep_chan(cid, seen.get(cid, '')):
                el.clear(); continue
            try:
                st, sp = pdate(el.get('start')), pdate(el.get('stop') or el.get('start'))
            except Exception:
                el.clear(); continue
            if sp <= DAY0 or st >= END:
                el.clear(); continue
            title = (el.findtext('title') or '').strip()
            sub = (el.findtext('sub-title') or '').strip()
            desc = (el.findtext('desc') or '').strip()
            cats = [c.text or '' for c in el.findall('category')]
            cat = next((c for c in cats if c and c.lower() not in ('sports', 'sport')), cats[0] if cats else '')
            if cats and any(c.lower() in ('sport', 'sports') for c in cats) and not SPORT_CAT.search(cat or ''):
                cat = 'Sport'
            txt = ' '.join([title, sub, ' '.join(cats)])
            chname = seen.get(cid, cid)
            is_sport = bool(SPORT_CAT.search(' '.join(cats)) or re.match(r'^(football|rugby|tennis|basket|handball|volley|'
                                                                            r'cyclisme|biathlon|ski|boxe|golf|athlétisme|natation|'
                                                                            r'formule|moto|snooker|fléchettes)\b', title, re.I))
            if re.search(r'e-?sport|eligue', txt, re.I):
                is_sport = True
            is_foot = bool(is_sport and FOOT_RE.search(txt + ' ' + desc[:120]) and not NOT_FOOT.search(txt))
            if not is_foot and re.search(r'sky ?sp.*(football|pl\b|fball)|ligue ?1|laliga|calcio|bundesliga|sport.?tv', cid, re.I) and is_sport and not NOT_FOOT.search(txt):
                is_foot = bool(re.search(r'\bv\b|\bvs\b|/| - ', title))
            if sport_only and not is_sport:
                el.clear(); continue
            live = bool(LIVE_RE.search(title + ' ' + sub))
            nantes = bool(NANTES_RE.search(txt + ' ' + desc) and (is_foot or 'Football' in cats) and not NOT_FOOT.search(txt))
            g = grp
            if lang_from_id and grp == 'int' and re.search(r'ENGLISH|_EN\.bein$', cid) and 'ENGLISH' in cid:
                g = 'en'
            key = cid
            if key not in channels:
                channels[key] = {'id': cid, 'n': chan_pretty(cid, chname, grp), 'g': g, 'c': country_of(cid, grp)}
            if (sp - st).total_seconds() > 6 * 3600:
                is_sport = is_foot = nantes = False
                if sport_only:
                    el.clear(); continue
            flags = (1 if is_sport else 0) | (2 if is_foot else 0) | (4 if live else 0) | (8 if nantes else 0)
            progs.append((key, int(st.timestamp() // 60), int((sp - st).total_seconds() // 60), title, sub, cat, desc, flags))
            el.clear()

def fr_keep(cid, name):
    return True

# 1. Francophones
parse(os.path.join(SRC, 'xmltv.xml'), 'fr', fr_keep)

# 2. Royaume-Uni : chaînes sport + sport des grandes chaînes gratuites
UK_SPORT = re.compile(r'sky.?sp|skysp|tnt.?sport|tnts|premier.?sports|eurosport|talksport|laliga|viaplay|amazon|dazn|'
                      r'^bbc\.(one|two)|^itv1|^itv4|^channel4|^channel\.?5|^5\b|^bbc\.three', re.I)
UK_SKIP = re.compile(r'\+1|radio|\.r\d|\.r\.|bbc\.one\.(?!lon)', re.I)
parse(os.path.join(SRC, 'epg_ripper_UK1.xml'), 'en', lambda c, n: bool(UK_SPORT.search(c)) and not UK_SKIP.search(c), sport_only=True)

# 3. beIN international (versions anglaises = anglophone, arabes = ailleurs)
BEIN_KEEP = re.compile(r'(beIN_SPORTS(1|2|3|4|5|6|7)_DIGITAL|beIN_SPORTS_MAX\d|beIN_SPORTS\d_(ENGLISH|FRENCH)|NEW_beIN-SPORTS-MAX).*_EN\.bein$')
parse(os.path.join(SRC, 'epg_ripper_BEIN1.xml'), 'int', lambda c, n: bool(BEIN_KEEP.search(c)), sport_only=True, lang_from_id=True)
for ch in channels.values():
    if ch['id'].endswith('.bein') and 'FRENCH' in ch['id']:
        ch['g'] = 'frx'

# 4. Ailleurs : Espagne, Italie, Allemagne, Portugal (chaînes sport uniquement)
INT_SPORT = re.compile(r'dazn|laliga|movistar\.(deportes|liga|plus)|m\+\.laliga|eurosport|sky\.sport|sport\.?tv|sport1|'
                       r'sportdigital|rai\.[123]\b|rai\.sport|canal\+\.sport|sporting|benfica|eleven', re.I)
for f in ['ES1', 'IT1', 'DE1', 'PT1']:
    parse(os.path.join(SRC, f'epg_ripper_{f}.xml'), 'int', lambda c, n: bool(INT_SPORT.search(c)) and 'golf' not in c.lower(), sport_only=True)

# Groupes francophones : .fr = France ; le reste = francophones hors France
for ch in channels.values():
    if ch['g'] == 'fr' and not (ch['id'].endswith('.fr') or ch['id'].endswith('.frdrom')):
        ch['g'] = 'frx'
    cid, n = ch['id'], ch['n']
    if cid in TNT_NUM:
        ch['pay'] = 0; ch['num'] = TNT_NUM[cid]
    elif ch['g'] in ('en', 'int') or PAY_RE.search(cid + ' ' + n):
        ch['pay'] = 0 if FREE_FOREIGN.search(n) or FREE_FOREIGN.search(cid) else 1
    else:
        ch['pay'] = 2  # hors TNT (box, local, satellite)
    if re.search(r'^France3', cid) and cid != 'France3.fr':
        ch['pay'] = 0
    ch['sp'] = 1 if re.search(r'sport|bein|dazn|ligue1|eurosport|equipe|tnt|premier|laliga|movistar|fight|infosport|automoto|golf|equidia|sky\.?sp|skysp|calcio|olt?v', cid, re.I) else 0

# Garder seulement les chaînes avec des programmes, retirer les doublons de programmes
order_grp = {'fr': 0, 'frx': 1, 'en': 2, 'int': 3}
sport_rank = {c: i for i, c in enumerate(SPORT_FR_ORDER)}
def ckey(ch):
    return (order_grp[ch['g']], 0 if 'num' in ch else 1 if ch['id'] in sport_rank else 2 if ch['sp'] else 3,
            ch.get('num', sport_rank.get(ch['id'], 0)), norm(ch['n']))
used = {p[0] for p in progs}
clist = sorted([c for k, c in channels.items() if k in used], key=ckey)
cidx = {c['id']: i for i, c in enumerate(clist)}

cats = {}
def catid(c):
    if c not in cats: cats[c] = len(cats)
    return cats[c]

days = {}
sport = []
seen = set()
for (key, st, du, t, s, c, d, fl) in sorted(progs, key=lambda p: (cidx[p[0]], p[1])):
    k = (key, st)
    if k in seen: continue
    seen.add(k)
    ci = cidx[key]
    dkey = dt.datetime.fromtimestamp(max(st, int(DAY0.timestamp() // 60)) * 60, PARIS).strftime('%Y%m%d')
    if d and len(d) > 200:
        d = d[:197].rsplit(' ', 1)[0] + '…'
    row = [ci, st, du, t, s, catid(c), d, fl]
    days.setdefault(dkey, []).append(row)
    if fl & 1:
        sport.append([ci, st, du, t, s, row[5], fl, dkey])

for dkey, rows in days.items():
    with open(os.path.join(OUT, f'd{dkey}.json'), 'w') as f:
        json.dump(rows, f, ensure_ascii=False, separators=(',', ':'))
with open(os.path.join(OUT, 'sport.json'), 'w') as f:
    json.dump(sport, f, ensure_ascii=False, separators=(',', ':'))
meta = {
    'built': NOW.strftime('%Y-%m-%dT%H:%M:%SZ'),
    'days': sorted(days),
    'cats': [k for k, v in sorted(cats.items(), key=lambda kv: kv[1])],
    'ch': [{k: c[k] for k in ('id', 'n', 'g', 'c', 'pay', 'sp', 'num') if k in c} for c in clist],
    'cover': {g: max((p[1] + p[2] for p in progs if channels[p[0]]['g'] == g), default=0) for g in order_grp},
}
with open(os.path.join(OUT, 'meta.json'), 'w') as f:
    json.dump(meta, f, ensure_ascii=False, separators=(',', ':'))
print('chaînes', len(clist), {g: sum(1 for c in clist if c['g'] == g) for g in order_grp}, 'programmes', len(seen), 'sport', len(sport),
      'foot', sum(1 for s in sport if s[6] & 2), 'nantes', sum(1 for s in sport if s[6] & 8))
