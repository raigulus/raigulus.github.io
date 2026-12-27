"""Public GET checks from each runner. No credentials or insecure TLS fallback."""
import json
from datetime import datetime,timezone
from urllib.request import urlopen,Request
from xml.etree import ElementTree
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit
import ssl
HOST='raigulus.github.io'
def probe(path):
    row={'utc':datetime.now(timezone.utc).isoformat(),'path':path}
    try:
        with urlopen(Request('https://'+HOST+path,headers={'User-Agent':'RaigulusSiteCheck/1.0'}),timeout=12) as r:
            data=r.read(2048000)
            row.update(status=r.status,bytes=len(data))
            if r.status!=200 or urlsplit(r.url).netloc!=HOST or not r.url.startswith('https://'):raise ValueError('Destination')
            if path.endswith('.xml'):
                urls=[e.text for e in ElementTree.fromstring(data).iterfind('.//{*}loc')]
                if not urls or any(not x.startswith('https://'+HOST+'/') for x in urls):raise ValueError('Sitemap')
                row['locations']=len(urls)
            elif path.endswith('txt'):
                if b'Sitemap: https://raigulus.github.io/sitemap.xml' not in data:raise ValueError('Robots')
            elif b'<h1' not in data or b'noindex' in data.lower():raise ValueError('HTML')
            row['ok']=True
    except Exception as exc:
        err=getattr(exc,'reason',exc)
        row.update(ok=False,error='TLS' if isinstance(err,ssl.SSLError) else type(err).__name__,detail=str(err)[:120])
    return row
if __name__=='__main__':
    with ThreadPoolExecutor(4) as pool:
        rows=list(pool.map(probe,['/','/robots.txt','/sitemap.xml','/sitemap-all.xml','/sitemap-guides.xml','/division-2/loot/','/division-2/reset/','/division-2/build-maker/']))
    print(json.dumps(rows))
    if not all(r['ok'] for r in rows):raise SystemExit(1)
