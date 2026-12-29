"""Publish dated Raigulus briefings from the same feeds as EDI."""
import datetime as dt
import json
import re
import urllib.request
from html import escape as esc
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
SITE='https://raigulus.github.io'
DATA=ROOT/'assets/data'
HOME=ROOT/'weekly-briefing'
now=dt.datetime.now(dt.timezone.utc)
today=now.date()
read=lambda p:json.loads(p.read_text(encoding='utf8'))

def update():
    path=DATA/'weekly-news.json'
    stories={r['url']:r for r in read(path) if r['game']!='d2' or r['topic']!='build'} if path.exists() else {}
    for game,app in [('d4',2344520),('d2',2221490),('poe',2694490)]:
        url=f'https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/?appid={app}&feeds=steam_community_announcements&count=20&maxlength=40'
        try:
            with urllib.request.urlopen(url,timeout=8) as f:items=json.load(f)['appnews']['newsitems']
        except (OSError,ValueError,KeyError):
            print('Publisher unavailable',game)
            items=read(ROOT/'path-of-exile-2/publisher.json') if game=='poe' else []
        for r in items:
            if not str(r['gid']).isdigit():continue
            link=f"https://store.steampowered.com/news/app/{app}/view/{r['gid']}"
            title=' '.join(r['title'].split())
            topic='news'
            if game=='poe':
                for k,pat in [('maintenance','downtime|maintenance|restart'),('patch','hotfix|patch'),('drops','twitch drops')]:
                    if re.search(pat,title,re.I):
                        topic=k
                        break
            if game=='d2' and re.search(r'\b(scout|manhunt)\b',title,re.I):topic='scout'
            stories[link]=dict(game=game,topic=topic,title=title,url=link,date=int(r['date']))
    builds=(ROOT/'division-2/community-builds/index.html').read_text(encoding='utf8')
    pick=re.search(r'<strong>Build of the week</strong>.*?<h2><a href="(/division-2/community-builds/[a-f0-9]{16}/)">([^<]+)',builds)
    if pick:
        import html
        link=SITE+pick[1]
        stories[link]=dict(game='d2',topic='build',title='Community pick: '+html.unescape(pick[2]),url=link,date=int(now.replace(hour=0,minute=0,second=0).timestamp()))
    feed=sorted((r for r in stories.values() if 0<=now.timestamp()-r['date']<=8*86400),key=lambda r:-r['date'])
    path.write_text(json.dumps(feed,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    return feed

def publish(feed):
    anchor=today-dt.timedelta(days=(today.weekday()-1)%7)
    stamp=str(anchor)
    history=read(DATA/'rotation-history.json')['loot']
    days=[str(anchor-dt.timedelta(days=i)) for i in range(6,-1,-1)]
    samples=[(d,m,v) for d in days for m,v in history.get(d,[]) if v and v!='Pending']
    target=HOME/stamp
    if target.exists() or len(set(d for d,m,v in samples))<5 or stamp not in history:return
    cache=read(DATA/'escalation-target-loot.json')
    if cache['date']!=stamp or cache['status']!='ok':return
    counts=Counter(v for d,m,v in samples)
    top=counts.most_common(3)
    text=f'<h2>The Division 2</h2><p>From {days[0]} to {stamp}, {len(samples)} recorded mission slots covered {len(counts)} different targets. These are rotation counts, not drop chances.</p>'
    for name,n in top:
        hits=[d[5:]+' '+m for d,m,v in samples if v==name]
        text+=f'<p><strong>{esc(name)} · {n} slots</strong><br>{esc(" / ".join(hits))}</p>'
    caches=', '.join(r['item'] for r in cache.get('vendor_caches',[]) if r.get('item') and r['item']!='Pending')
    if caches:text+='<p>Reset day vendor caches · '+esc(caches)+'</p>'
    text+='<a href="/division-2/loot/">Current loot</a> · <a href="https://prototrack.gg/target-loot/target-loot.php">ProtoTrack source</a>'
    # The existing game timer uses the same 210-minute anchor.
    begin=dt.datetime.combine(anchor,dt.time(),tzinfo=dt.timezone.utc)
    origin=dt.datetime(2026,10,30,tzinfo=dt.timezone.utc)
    period=dt.timedelta(minutes=210)
    dates=[]
    for i in range(7):
        evening=begin+dt.timedelta(days=i,hours=18)
        boss=evening+(origin-evening)%period
        dates.append(boss.strftime('%a %d · %H:%M'))
    text+='<h2>Diablo IV</h2><p>First estimated World Boss at or after 18:00 UTC each day. Check the map before travelling.</p><p>'+'<br>'.join(dates)+'</p><a href="/diablo-4/world-boss-timer/">World Boss timer and calculation</a>'
    for game,label in [('poe','Path of Exile 2'),('d2','Division updates'),('d4','Diablo updates')]:
        rows=[x for x in feed if x['game']==game and x['date']>=now.timestamp()-604800][:3]
        if rows:text+='<h2>'+label+'</h2>'+''.join('<p><a href="'+esc(x['url'])+'">'+esc(x['title'])+'</a></p>' for x in rows)
    videos=[v for v in read(DATA/'videos.json') if v.get('game') in ('division-2','path-of-exile-2','diablo-4') and v.get('published_date') in days and v['youtube_url'].startswith('https://www.youtube.com/')]
    if videos:text+='<h2>From Raigulus</h2><a href="'+esc(videos[0]['youtube_url'])+'">'+esc(videos[0]['title'])+'</a>'
    home=HOME/'index.html'
    base=home.read_text(encoding='utf8')
    title='Gaming briefing · '+anchor.strftime('%d %b %Y')
    page=base.split('<main>')[0]+'<main><section id="weekly"><a href="/weekly-briefing/">All issues</a><h1>'+title+'</h1>'+text+'<p><a href="/notifications/#briefing">Personalize my weekly DM</a></p></section></main>'+base.split('</main>')[1]
    page=re.sub('<title>.*?</title>','<title>'+title+' | Raigulus</title>',page)
    page=re.sub('<meta name="description".*?>',f'<meta name="description" content="{stamp} · {len(samples)} Division 2 loot slots, {len(counts)} targets, Diablo IV evening boss estimates and publisher updates.">',page)
    link='/weekly-briefing/'+stamp+'/'
    target.mkdir()
    (target/'index.html').write_text(page.replace(SITE+'/weekly-briefing/"',SITE+link+'"'),encoding='utf8')
    home.write_text(base.replace('<!--issues-->','<!--issues--><p><a href="'+link+'">'+title+' →</a></p>'),encoding='utf8')
    inv=ROOT/'scripts/url-inventory.xml'
    inv.write_text(inv.read_text(encoding='utf8').replace('</urlset>',f'  <url><loc>{SITE+link}</loc><lastmod>{today}</lastmod></url>\n</urlset>'),encoding='utf8')
if __name__=='__main__':publish(update())
