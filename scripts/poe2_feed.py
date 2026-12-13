"""Update public PoE 2 currency estimates. Preserve stale data on upstream errors."""
from datetime import datetime,timezone
import json,sys,math,urllib.request,urllib.parse
from pathlib import Path

ECON="https://poe.ninja/poe2/api/economy/"
def fetch(url):
    req=urllib.request.Request(url,headers={"User-Agent":"Raigulus-PoE2/1.0 (+https://raigulus.github.io/path-of-exile-2/)"})
    with urllib.request.urlopen(req,timeout=16) as r:
        return r.read(3000000).decode("utf8")
def market(league):
    d=json.loads(fetch(ECON+'exchange/current/overview?'+urllib.parse.urlencode({'league':league['id'],'type':'Currency'})))
    names={x['id']:x['name'] for x in d['items']+d['core']['items']}
    primary=d['core']['primary']
    quotes={names[primary]:1}
    for key,val in d['core']['rates'].items():
        if key in names and val>0:quotes[names[key]]=1/val
    for line in d['lines']:
        v=line.get('primaryValue')
        if v and v>0 and math.isfinite(v) and line['id'] in names:quotes.setdefault(names[line['id']],v)
    if len(quotes)<4:raise ValueError('incomplete economy')
    return dict(league=league['name'],unit=names[primary],quotes=quotes)
def refresh(file):
    d=json.loads(file.read_text(encoding='utf8')) if file.exists() else {}
    stamp=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:00Z')
    try:
        league=json.loads(fetch(ECON+'leagues'))[0]
        d={'economy':dict(market(league),checked=stamp)}
    except Exception as exc:
        raise SystemExit('Market unavailable, previous snapshot kept: '+type(exc).__name__)
    if d:
        file.write_text(json.dumps(d,ensure_ascii=False,indent=1)+'\n',encoding='utf8')
    return d
if __name__=='__main__':
    refresh(Path(sys.argv[1] if len(sys.argv)>1 else 'path-of-exile-2/feed.json'))
